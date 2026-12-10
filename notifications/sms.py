"""
FoodGuard AI — SMS Phone Validation & Provider Abstraction.

Supports:
- "none"   (NullSMSProvider, default — never claims delivery without credentials)
- "msg91"  (India DLT-compliant REST API via MSG91 Flow v5)
- "twilio" (Twilio Messages REST API)

Privacy:
  Plaintext phone numbers are normalized in-memory only for validation and the
  outbound provider payload. Never log raw phone numbers or credentials.
"""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from django.conf import settings

SMSOutcome = Literal["sent", "failed", "unconfigured"]

_E164_RE = re.compile(r"^\+[1-9]\d{9,14}$")
_INDIAN_10_RE = re.compile(r"^[6-9]\d{9}$")


@dataclass(frozen=True)
class PhoneValidationResult:
    is_valid: bool
    normalized: str | None
    masked: str
    error_code: str = ""
    error_reason: str = ""


def mask_phone(digits_or_e164: str) -> str:
    """Return a masked representation preserving only the last 2–4 digits."""
    digits = re.sub(r"\D", "", digits_or_e164 or "")
    if not digits:
        return ""
    if len(digits) <= 4:
        return "*" * len(digits)
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def validate_and_normalize_phone(
    raw_phone: str | None,
    *,
    default_country_code: str | None = None,
) -> PhoneValidationResult:
    """
    Validate and normalize a customer's registered phone number into E.164 format.

    Supports:
    - E.164 international numbers (e.g. "+919876543210", "+14155552671")
    - Indian 10-digit mobile numbers ("9876543210" -> "+919876543210")
    - Trunk-prefixed Indian numbers ("09876543210" -> "+919876543210")
    - 12-digit India country-prefixed without plus ("919876543210" -> "+919876543210")
    """
    if raw_phone is None or not str(raw_phone).strip():
        return PhoneValidationResult(
            is_valid=False,
            normalized=None,
            masked="",
            error_code="missing_phone_number",
            error_reason="Customer profile does not have a registered phone number.",
        )

    raw_str = str(raw_phone).strip()
    if re.search(r"[A-Za-z]", raw_str):
        return PhoneValidationResult(
            is_valid=False,
            normalized=None,
            masked="",
            error_code="invalid_phone_number",
            error_reason="Registered phone number contains invalid characters.",
        )

    compact = re.sub(r"[\s\-()]+", "", raw_str)
    country = (default_country_code or getattr(settings, "SMS_DEFAULT_COUNTRY_CODE", "+91") or "+91").strip()
    if not country.startswith("+"):
        country = f"+{country}"

    candidate: str | None = None
    if compact.startswith("+"):
        if _E164_RE.match(compact):
            candidate = compact
    elif _INDIAN_10_RE.match(compact):
        candidate = f"{country}{compact}"
    elif len(compact) == 11 and compact.startswith("0") and _INDIAN_10_RE.match(compact[1:]):
        candidate = f"{country}{compact[1:]}"
    elif len(compact) == 12 and compact.startswith("91") and _INDIAN_10_RE.match(compact[2:]):
        candidate = f"+{compact}"

    if candidate is None or not _E164_RE.match(candidate):
        return PhoneValidationResult(
            is_valid=False,
            normalized=None,
            masked=mask_phone(compact),
            error_code="invalid_phone_number",
            error_reason="Registered phone number is not a valid SMS-capable number.",
        )

    # Reject obvious repeated-digit placeholders such as +919999999999 or +910000000000
    subscriber = candidate[len(country):] if candidate.startswith(country) else candidate[1:]
    if len(set(subscriber)) <= 1:
        return PhoneValidationResult(
            is_valid=False,
            normalized=None,
            masked=mask_phone(candidate),
            error_code="invalid_phone_number",
            error_reason="Registered phone number appears to be a placeholder value.",
        )

    return PhoneValidationResult(
        is_valid=True,
        normalized=candidate,
        masked=mask_phone(candidate),
    )


@dataclass(frozen=True)
class SMSDispatchResult:
    outcome: SMSOutcome
    provider: str
    message_id: str = ""
    response_payload: dict[str, Any] = field(default_factory=dict)
    failure_reason: str = ""


class SMSProvider(Protocol):
    name: str

    def send_complaint_resolved(
        self,
        *,
        to_e164: str,
        complaint_id: int,
        message: str,
    ) -> SMSDispatchResult:
        ...


class NullSMSProvider:
    """Honest default provider when no SMS gateway is configured."""

    name = "none"

    def send_complaint_resolved(
        self,
        *,
        to_e164: str,
        complaint_id: int,
        message: str,
    ) -> SMSDispatchResult:
        return SMSDispatchResult(
            outcome="unconfigured",
            provider=self.name,
            response_payload={"configured": False},
            failure_reason="SMS provider is not configured (SMS_PROVIDER=none).",
        )


class MSG91SMSProvider:
    """
    India DLT-compliant MSG91 Flow v5 API provider.

    Requires env vars:
    - MSG91_AUTH_KEY
    - MSG91_TEMPLATE_ID (DLT-registered template matching message variables)
    Optional:
    - MSG91_SENDER_ID (6-char DLT header)
    - MSG91_FLOW_URL
    """

    name = "msg91"

    def send_complaint_resolved(
        self,
        *,
        to_e164: str,
        complaint_id: int,
        message: str,
    ) -> SMSDispatchResult:
        auth_key = getattr(settings, "MSG91_AUTH_KEY", "").strip()
        template_id = getattr(settings, "MSG91_TEMPLATE_ID", "").strip()
        sender_id = getattr(settings, "MSG91_SENDER_ID", "").strip()
        flow_url = getattr(settings, "MSG91_FLOW_URL", "https://control.msg91.com/api/v5/flow").strip()
        timeout = int(getattr(settings, "SMS_REQUEST_TIMEOUT_SECONDS", 5))

        if not auth_key or not template_id:
            return SMSDispatchResult(
                outcome="unconfigured",
                provider=self.name,
                response_payload={"configured": False},
                failure_reason="MSG91 credentials unavailable (MSG91_AUTH_KEY and MSG91_TEMPLATE_ID are required).",
            )

        mobile_digits = to_e164.lstrip("+")
        payload: dict[str, Any] = {
            "template_id": template_id,
            "short_url": "0",
            "recipients": [
                {
                    "mobiles": mobile_digits,
                    "complaint_id": str(complaint_id),
                    "message": message,
                }
            ],
        }
        if sender_id:
            payload["sender"] = sender_id

        req = urllib.request.Request(
            flow_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "accept": "application/json",
                "content-type": "application/json",
                "authkey": auth_key,
            },
            method="POST",
        )
        return _execute_http_json_request(req, provider_name=self.name, timeout=timeout)


class TwilioSMSProvider:
    """
    Twilio Programmable Messaging REST API provider.

    Requires env vars:
    - TWILIO_ACCOUNT_SID
    - TWILIO_AUTH_TOKEN
    - TWILIO_FROM_NUMBER
    """

    name = "twilio"

    def send_complaint_resolved(
        self,
        *,
        to_e164: str,
        complaint_id: int,
        message: str,
    ) -> SMSDispatchResult:
        account_sid = getattr(settings, "TWILIO_ACCOUNT_SID", "").strip()
        auth_token = getattr(settings, "TWILIO_AUTH_TOKEN", "").strip()
        from_number = getattr(settings, "TWILIO_FROM_NUMBER", "").strip()
        timeout = int(getattr(settings, "SMS_REQUEST_TIMEOUT_SECONDS", 5))

        if not account_sid or not auth_token or not from_number:
            return SMSDispatchResult(
                outcome="unconfigured",
                provider=self.name,
                response_payload={"configured": False},
                failure_reason=(
                    "Twilio credentials unavailable (TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, "
                    "and TWILIO_FROM_NUMBER are required)."
                ),
            )

        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
        form_data = urllib.parse.urlencode(
            {
                "To": to_e164,
                "From": from_number,
                "Body": message,
            }
        ).encode("utf-8")
        basic_auth = base64.b64encode(f"{account_sid}:{auth_token}".encode("utf-8")).decode("ascii")
        req = urllib.request.Request(
            url,
            data=form_data,
            headers={
                "Authorization": f"Basic {basic_auth}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        return _execute_http_json_request(req, provider_name=self.name, timeout=timeout)


def _sanitize_provider_json(data: Any) -> dict[str, Any]:
    """Keep safe diagnostic fields only; drop any echoed phone/token fields."""
    if not isinstance(data, dict):
        return {}
    safe_keys = ("type", "request_id", "message", "sid", "status", "code", "error_code")
    return {k: data[k] for k in safe_keys if k in data}


def _execute_http_json_request(
    req: urllib.request.Request,
    *,
    provider_name: str,
    timeout: int,
) -> SMSDispatchResult:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            http_status = getattr(resp, "status", 200)
            raw_body = resp.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw_body) if raw_body else {}
            except ValueError:
                parsed = {}
            sanitized = _sanitize_provider_json(parsed)
            sanitized["http_status"] = http_status

            # MSG91 returns {"type": "error", "message": "..."} even on HTTP 200/400
            if isinstance(parsed, dict) and parsed.get("type") == "error":
                return SMSDispatchResult(
                    outcome="failed",
                    provider=provider_name,
                    response_payload=sanitized,
                    failure_reason=str(parsed.get("message") or "SMS provider returned error payload."),
                )

            message_id = str(
                parsed.get("sid")
                or parsed.get("request_id")
                or ""
            ) if isinstance(parsed, dict) else ""
            return SMSDispatchResult(
                outcome="sent",
                provider=provider_name,
                message_id=message_id,
                response_payload=sanitized,
            )
    except urllib.error.HTTPError as exc:
        body_text = ""
        try:
            body_text = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(body_text) if body_text else {}
        except Exception:
            parsed = {}
        sanitized = _sanitize_provider_json(parsed)
        sanitized["http_status"] = exc.code
        reason = (
            str(parsed.get("message"))
            if isinstance(parsed, dict) and parsed.get("message")
            else f"HTTP {exc.code} from SMS provider."
        )
        return SMSDispatchResult(
            outcome="failed",
            provider=provider_name,
            response_payload=sanitized,
            failure_reason=reason,
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return SMSDispatchResult(
            outcome="failed",
            provider=provider_name,
            response_payload={"error_type": type(exc).__name__},
            failure_reason=f"SMS provider network/timeout error: {type(exc).__name__}",
        )


def get_sms_provider() -> SMSProvider:
    name = getattr(settings, "SMS_PROVIDER", "none").strip().lower()
    if name == "msg91":
        return MSG91SMSProvider()
    if name == "twilio":
        return TwilioSMSProvider()
    return NullSMSProvider()


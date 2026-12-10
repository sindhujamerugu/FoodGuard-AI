"""
FoodGuard AI — Notification Service.

Responsibilities
----------------
- Create Notification rows for a recipient or a set of recipients.
- Provide the `notify_reviewers_and_admins` fan-out helper used by other
  apps' services when an event needs to reach the operational team rather
  than one specific user.

No realtime/websocket/queue infrastructure — notifications are plain
synchronous DB writes, polled by the client via GET /api/v1/notifications/.
This module has no opinion on *when* to notify; callers (food_reports,
ai_analysis, complaints, escalation services) decide that.
"""

import logging

from django.db import transaction
from django.utils import timezone

from notifications.models import Notification, SMSDeliveryLog
from notifications.sms import get_sms_provider, validate_and_normalize_phone
from users.models import User

logger = logging.getLogger("foodguard")

_STAFF_ROLES = [User.Role.REVIEWER, User.Role.ADMIN]


def format_complaint_resolved_sms(complaint_id: int) -> str:
    return (
        f"Your FoodGuard AI complaint {complaint_id} has been marked as resolved. "
        "Log in to view the resolution details."
    )


class NotificationService:

    def notify(
        self,
        *,
        recipient,
        event_type: str,
        message: str,
        related_report=None,
        related_complaint=None,
    ) -> Notification:
        return Notification.objects.create(
            recipient=recipient,
            event_type=event_type,
            message=message,
            related_report=related_report,
            related_complaint=related_complaint,
        )

    def notify_reviewers_and_admins(
        self,
        *,
        event_type: str,
        message: str,
        related_report=None,
        related_complaint=None,
    ) -> list[Notification]:
        staff = User.objects.filter(role__in=_STAFF_ROLES)
        return [
            self.notify(
                recipient=user,
                event_type=event_type,
                message=message,
                related_report=related_report,
                related_complaint=related_complaint,
            )
            for user in staff
        ]

    def send_complaint_resolved_sms(self, complaint_id: int) -> SMSDeliveryLog | None:
        """
        Dispatch an idempotent SMS notification when a complaint is resolved.

        Never exposes plaintext phone numbers in logs and never raises if the
        provider is unavailable or unconfigured — delivery outcome is recorded on
        SMSDeliveryLog instead so complaint resolution is never blocked.
        """
        from complaints.models import Complaint

        try:
            with transaction.atomic():
                complaint = (
                    Complaint.objects.select_related("customer")
                    .filter(pk=complaint_id)
                    .first()
                )
                if complaint is None:
                    return None

                message = format_complaint_resolved_sms(complaint.pk)
                log_entry, _ = SMSDeliveryLog.objects.get_or_create(
                    complaint=complaint,
                    event_type="COMPLAINT_RESOLVED",
                    defaults={
                        "recipient": complaint.customer,
                        "message_body": message,
                    },
                )
                log_entry = SMSDeliveryLog.objects.select_for_update().get(pk=log_entry.pk)
                if log_entry.status == SMSDeliveryLog.DeliveryStatus.SENT:
                    return log_entry

                raw_phone = complaint.customer.phone if complaint.customer_id else ""
                phone_check = validate_and_normalize_phone(raw_phone)
                provider = get_sms_provider()

                log_entry.recipient = complaint.customer
                log_entry.recipient_masked = phone_check.masked
                log_entry.message_body = message
                log_entry.provider = provider.name
                log_entry.attempt_count += 1
                log_entry.last_attempt_at = timezone.now()

                if not phone_check.is_valid or not phone_check.normalized:
                    if phone_check.error_code == "missing_phone_number":
                        log_entry.status = SMSDeliveryLog.DeliveryStatus.SKIPPED_NO_PHONE
                    else:
                        log_entry.status = SMSDeliveryLog.DeliveryStatus.SKIPPED_INVALID_PHONE
                    log_entry.failure_reason = phone_check.error_reason
                    log_entry.provider_response = {
                        "skipped": True,
                        "reason_code": phone_check.error_code,
                    }
                    log_entry.save()
                    logger.info(
                        "Skipped resolution SMS for complaint_id=%s status=%s reason_code=%s",
                        complaint.pk,
                        log_entry.status,
                        phone_check.error_code,
                    )
                    return log_entry

                result = provider.send_complaint_resolved(
                    to_e164=phone_check.normalized,
                    complaint_id=complaint.pk,
                    message=message,
                )
                log_entry.provider = result.provider
                log_entry.provider_message_id = result.message_id
                log_entry.provider_response = result.response_payload

                if result.outcome == "sent":
                    log_entry.status = SMSDeliveryLog.DeliveryStatus.SENT
                    log_entry.sent_at = timezone.now()
                    log_entry.failure_reason = ""
                elif result.outcome == "unconfigured":
                    log_entry.status = SMSDeliveryLog.DeliveryStatus.SKIPPED_UNCONFIGURED
                    log_entry.failure_reason = result.failure_reason
                else:
                    log_entry.status = SMSDeliveryLog.DeliveryStatus.FAILED
                    log_entry.failure_reason = result.failure_reason

                log_entry.save()
                logger.info(
                    "Processed resolution SMS for complaint_id=%s provider=%s status=%s attempt=%s",
                    complaint.pk,
                    log_entry.provider,
                    log_entry.status,
                    log_entry.attempt_count,
                )
                return log_entry
        except Exception:
            logger.exception(
                "Unexpected error while recording/sending resolution SMS for complaint_id=%s",
                complaint_id,
            )
            return None

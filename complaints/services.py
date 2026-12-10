"""
FoodGuard AI — Complaint Service Layer.

Responsibilities
----------------
- Validate FoodReport ownership before creation
- Verify FoodReport is in SUBMITTED status
- Prevent duplicate complaints per FoodReport
- Derive customer, restaurant, original_language from context (never from client)
- Create Complaint record
- Validate and execute status transitions
- Set / clear resolved_at appropriately

No AI logic. No escalation logic. No translation logic.
"""

from django.db import transaction
from django.utils import timezone

from food_reports.models import FoodReport
from complaints.models import Complaint


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class ComplaintError(Exception):
    """Generic complaint business-rule violation."""


# ---------------------------------------------------------------------------
# Valid status transitions
# ---------------------------------------------------------------------------

# Maps current status → allowed next statuses (reviewer/admin only)
_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    Complaint.Status.SUBMITTED: {
        Complaint.Status.UNDER_REVIEW,
    },
    Complaint.Status.UNDER_REVIEW: {
        Complaint.Status.SUBMITTED,   # revert with documented reason
        Complaint.Status.RESOLVED,
    },
    Complaint.Status.RESOLVED: {
        Complaint.Status.CLOSED,
    },
    Complaint.Status.CLOSED: set(),  # terminal state
}

# Statuses that represent resolution (trigger resolved_at timestamp)
_RESOLVED_STATUSES = {Complaint.Status.RESOLVED, Complaint.Status.CLOSED}


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class ComplaintService:
    """
    Encapsulates complaint creation and lifecycle management.

    Usage — creation
    ----------------
    service = ComplaintService()
    complaint = service.create(
        food_report=report,
        requesting_user=request.user,
        title=..., description=..., category=...
    )

    Usage — update (reviewer/admin)
    --------------------------------
    complaint = service.update(complaint, validated_data)
    """

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------

    @transaction.atomic
    def create(
        self,
        *,
        food_report: FoodReport,
        requesting_user,
        title: str,
        description: str,
        category: str,
    ) -> Complaint:
        """
        Validate and create a Complaint.

        Raises ComplaintError on any rule violation.
        """
        self._check_report_ownership(food_report, requesting_user)
        self._check_report_submitted(food_report)
        self._check_no_existing_complaint(food_report)

        complaint = Complaint.objects.create(
            food_report=food_report,
            customer=requesting_user,
            # Derived server-side — never from the client
            restaurant=food_report.restaurant,
            original_language=requesting_user.preferred_language,
            title=title,
            description=description,
            category=category,
            status=Complaint.Status.SUBMITTED,
            priority=Complaint.Priority.LOW,
        )

        from investigations.models import InvestigationAuditEvent
        from investigations.services import InvestigationAuditService

        InvestigationAuditService.record_event(
            event_type=InvestigationAuditEvent.EventType.COMPLAINT_CREATED,
            summary=f"Customer complaint filed ({complaint.category}, {complaint.priority}).",
            food_report=food_report,
            complaint=complaint,
            actor=requesting_user,
            metadata={
                "complaint_id": complaint.pk,
                "category": complaint.category,
                "priority": complaint.priority,
                "status": complaint.status,
                "dedup_key": f"complaint_created:{complaint.pk}",
            },
        )

        from notifications.models import Notification
        from notifications.services import NotificationService
        # Reviewers and Admins are always the recipients/fallbacks for incoming complaints
        NotificationService().notify_reviewers_and_admins(
            event_type=Notification.EventType.COMPLAINT_SUBMITTED,
            message=f"New complaint filed: \"{complaint.title}\".",
            related_complaint=complaint,
        )

        # Notify the restaurant owner ONLY if the restaurant has a verified claimed owner
        if complaint.restaurant.owner_id is not None and complaint.restaurant.is_verified:
            NotificationService().notify(
                recipient=complaint.restaurant.owner,
                event_type=Notification.EventType.COMPLAINT_SUBMITTED,
                message=f"New complaint filed for {complaint.restaurant.name}: \"{complaint.title}\".",
                related_complaint=complaint,
            )

        # ── Prototype officer auto-assignment ──────────────────────
        # Savepoint keeps officer assignment + audit event atomic without
        # rolling back complaint creation if assignment fails.
        try:
            from food_safety_officers.services import assign_complaint as _assign
            with transaction.atomic():
                _assign(complaint)
        except Exception:
            import logging
            logging.getLogger("foodguard").exception(
                "Officer auto-assignment failed for complaint_id=%s — "
                "complaint was still created successfully.", complaint.pk
            )

        return complaint

    # ------------------------------------------------------------------
    # Update (reviewer / admin only)
    # ------------------------------------------------------------------

    @transaction.atomic
    def update(self, complaint: Complaint, validated_data: dict, actor=None) -> Complaint:
        """
        Apply a validated partial update to an existing Complaint.

        Handles:
        - CLOSED complaint immutability
        - status transition validation
        - resolved_at / resolved_by accountability bookkeeping
        - transactional audit events
        """
        if complaint.status == Complaint.Status.CLOSED:
            raise ComplaintError(
                "Complaint is in terminal status 'CLOSED' and cannot be modified."
            )

        old_status = complaint.status
        old_priority = complaint.priority
        new_status = validated_data.get("status")
        new_priority = validated_data.get("priority")
        status_changed = bool(new_status and new_status != old_status)
        priority_changed = bool(new_priority and new_priority != old_priority)

        if status_changed:
            self._check_status_transition(old_status, new_status)

        for attr, value in validated_data.items():
            setattr(complaint, attr, value)

        # Manage resolved_at and resolved_by based on the resulting status
        current_status = getattr(complaint, "status")
        if current_status in _RESOLVED_STATUSES:
            if complaint.resolved_at is None:
                complaint.resolved_at = timezone.now()
            if actor is not None and (complaint.resolved_by_id is None or current_status == Complaint.Status.RESOLVED):
                complaint.resolved_by = actor
        else:
            complaint.resolved_at = None
            complaint.resolved_by = None

        complaint.save()

        from investigations.models import InvestigationAuditEvent
        from investigations.services import InvestigationAuditService

        if status_changed:
            if current_status == Complaint.Status.CLOSED:
                evt_type = InvestigationAuditEvent.EventType.INVESTIGATION_CLOSED
                summary = f"Investigation closed ({old_status} -> CLOSED)."
            elif current_status == Complaint.Status.RESOLVED:
                evt_type = InvestigationAuditEvent.EventType.INVESTIGATION_RESOLVED
                summary = f"Investigation resolved ({old_status} -> RESOLVED)."
            else:
                evt_type = InvestigationAuditEvent.EventType.COMPLAINT_STATUS_CHANGED
                summary = f"Complaint status changed ({old_status} -> {current_status})."

            InvestigationAuditService.record_event(
                event_type=evt_type,
                summary=summary,
                food_report=complaint.food_report,
                complaint=complaint,
                actor=actor,
                metadata={
                    "complaint_id": complaint.pk,
                    "from_status": old_status,
                    "to_status": current_status,
                    "has_resolution_notes": bool((complaint.resolution_notes or "").strip()),
                },
            )

        if priority_changed:
            InvestigationAuditService.record_event(
                event_type=InvestigationAuditEvent.EventType.COMPLAINT_PRIORITY_CHANGED,
                summary=f"Complaint priority changed ({old_priority} -> {complaint.priority}).",
                food_report=complaint.food_report,
                complaint=complaint,
                actor=actor,
                metadata={
                    "complaint_id": complaint.pk,
                    "from_priority": old_priority,
                    "to_priority": complaint.priority,
                },
            )

        if status_changed and complaint.customer_id is not None:
            from notifications.models import Notification
            from notifications.services import NotificationService
            NotificationService().notify(
                recipient=complaint.customer,
                event_type=Notification.EventType.COMPLAINT_STATUS_CHANGED,
                message=(
                    f"Your complaint \"{complaint.title}\" status changed to "
                    f"{complaint.get_status_display()}."
                ),
                related_complaint=complaint,
            )

        if status_changed and current_status == Complaint.Status.RESOLVED:
            from notifications.services import NotificationService
            resolved_complaint_id = complaint.pk
            transaction.on_commit(
                lambda cid=resolved_complaint_id: NotificationService().send_complaint_resolved_sms(cid)
            )

        return complaint

    # ------------------------------------------------------------------
    # Private guards
    # ------------------------------------------------------------------

    def _check_report_ownership(self, food_report: FoodReport, user) -> None:
        if food_report.customer_id != user.pk:
            raise ComplaintError(
                "You can only file a complaint for your own food report."
            )

    def _check_report_submitted(self, food_report: FoodReport) -> None:
        if food_report.status != FoodReport.Status.SUBMITTED:
            raise ComplaintError(
                "A complaint can only be filed against a SUBMITTED food report. "
                f"This report is currently '{food_report.get_status_display()}'."
            )

    def _check_no_existing_complaint(self, food_report: FoodReport) -> None:
        if Complaint.objects.filter(food_report=food_report).exists():
            raise ComplaintError(
                "A complaint already exists for this food report. "
                "Only one complaint per report is permitted."
            )

    def _check_status_transition(
        self, current: str, requested: str
    ) -> None:
        allowed = _ALLOWED_TRANSITIONS.get(current, set())
        if requested not in allowed:
            raise ComplaintError(
                f"Status transition from '{current}' to '{requested}' is not allowed. "
                f"Allowed transitions from '{current}': "
                + (", ".join(sorted(allowed)) if allowed else "none (terminal state)")
            )

"""
FoodGuard AI — Escalation Service Layer.

Responsibilities
----------------
- Validate complaint existence and review state
- Derive created_by, original_language from context (never from client)
- Validate assigned_to role (must be REVIEWER or ADMIN)
- Prevent active-duplicate escalation per complaint
- Create escalation record
- Validate and execute status transitions
- Manage resolved_at timestamp

No AI logic. No notification logic. No translation logic.
"""

from django.db import transaction
from django.utils import timezone

from complaints.models import Complaint, ReviewerActivity
from escalation.models import Escalation, EscalationHistory
from users.models import User


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class EscalationError(Exception):
    """Raised when an escalation business rule is violated."""


# ---------------------------------------------------------------------------
# Allowed status transitions
# ---------------------------------------------------------------------------

_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    Escalation.Status.PENDING: {Escalation.Status.IN_REVIEW},
    Escalation.Status.IN_REVIEW: {Escalation.Status.RESOLVED},
    Escalation.Status.RESOLVED: {Escalation.Status.CLOSED},
    Escalation.Status.CLOSED: set(),  # terminal
}

_RESOLVED_STATUSES = {Escalation.Status.RESOLVED, Escalation.Status.CLOSED}

# Roles permitted to be assigned to an escalation
_ASSIGNABLE_ROLES = {User.Role.REVIEWER, User.Role.ADMIN}


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class EscalationService:
    """
    Encapsulates escalation creation and lifecycle management.

    Usage — creation
    ----------------
    service = EscalationService()
    escalation = service.create(
        complaint=complaint,
        requesting_user=request.user,
        escalation_level=...,
        reason=...,
        assigned_to_user=...  # optional
    )

    Usage — update
    --------------
    escalation = service.update(escalation, validated_data)
    """

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------

    def create(
        self,
        *,
        complaint: Complaint,
        requesting_user,
        escalation_level: str,
        reason: str,
        assigned_to_user=None,
    ) -> Escalation:
        self._check_complaint_status(complaint)
        self._check_no_active_escalation(complaint)
        if assigned_to_user is not None:
            self._check_assignee_role(assigned_to_user)

        escalation = Escalation.objects.create(
            complaint=complaint,
            created_by=requesting_user,
            assigned_to=assigned_to_user,
            escalation_level=escalation_level,
            reason=reason,
            original_language=requesting_user.preferred_language,
            status=Escalation.Status.PENDING,
        )

        EscalationHistory.objects.create(
            escalation=escalation,
            actor=requesting_user,
            action=EscalationHistory.Action.CREATED,
            to_level=escalation_level,
            new_assignee=assigned_to_user,
            new_status=Escalation.Status.PENDING,
            reason=reason,
        )

        self._record_review_activity(
            actor=requesting_user,
            escalation=escalation,
            complaint=complaint,
            action_type=ReviewerActivity.ActionType.ESCALATION_CREATED,
            summary=(
                f"Escalation #{escalation.pk} for complaint #{complaint.pk} created "
                f"by {requesting_user.full_name} ({escalation_level})"
            ),
            metadata={
                "complaint_id": complaint.pk,
                "escalation_level": escalation_level,
                "status": Escalation.Status.PENDING,
                "assigned_to_id": getattr(assigned_to_user, "pk", None),
            },
        )

        from notifications.models import Notification
        from notifications.services import NotificationService
        message = f"Escalation created for complaint \"{complaint.title}\"."
        if assigned_to_user is not None:
            NotificationService().notify(
                recipient=assigned_to_user,
                event_type=Notification.EventType.ESCALATION_CREATED,
                message=message,
                related_complaint=complaint,
            )
        else:
            NotificationService().notify_reviewers_and_admins(
                event_type=Notification.EventType.ESCALATION_CREATED,
                message=message,
                related_complaint=complaint,
            )

        return escalation

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(self, escalation: Escalation, validated_data: dict, requesting_user=None) -> Escalation:
        previous_status = escalation.status
        previous_assignee = escalation.assigned_to
        previous_level = escalation.escalation_level
        new_status = validated_data.get("status")
        if new_status and new_status != escalation.status:
            self._check_status_transition(escalation.status, new_status)

        new_assignee = validated_data.get("assigned_to")
        if new_assignee is not None:
            self._check_assignee_role(new_assignee)

        for attr, value in validated_data.items():
            setattr(escalation, attr, value)

        # Manage resolved_at
        if escalation.status in _RESOLVED_STATUSES:
            if escalation.resolved_at is None:
                escalation.resolved_at = timezone.now()
        else:
            escalation.resolved_at = None

        actor = requesting_user if (requesting_user and getattr(requesting_user, "is_authenticated", False)) else escalation.created_by

        with transaction.atomic():
            escalation.save()

            if new_status == Escalation.Status.CLOSED:
                hist_action = EscalationHistory.Action.CLOSED
            elif new_status == Escalation.Status.RESOLVED:
                hist_action = EscalationHistory.Action.RESOLVED
            elif new_status and new_status != previous_status:
                hist_action = EscalationHistory.Action.STATUS_CHANGED
            elif escalation.assigned_to_id != getattr(previous_assignee, "pk", None):
                hist_action = EscalationHistory.Action.REASSIGNED
            elif escalation.escalation_level != previous_level:
                hist_action = EscalationHistory.Action.LEVEL_CHANGED
            else:
                hist_action = EscalationHistory.Action.STATUS_CHANGED

            EscalationHistory.objects.create(
                escalation=escalation,
                actor=actor,
                action=hist_action,
                from_level=previous_level,
                to_level=escalation.escalation_level,
                previous_assignee=previous_assignee,
                new_assignee=escalation.assigned_to,
                previous_status=previous_status,
                new_status=escalation.status,
                reason=escalation.resolution_notes or "",
            )

        self._record_review_activity(
            actor=actor,
            escalation=escalation,
            complaint=escalation.complaint,
            action_type=ReviewerActivity.ActionType.ESCALATION_UPDATED,
            summary=(
                f"Escalation #{escalation.pk} updated for complaint #{escalation.complaint.pk} "
                f"(status {previous_status} → {escalation.status})"
            ) if new_status and new_status != previous_status else (
                f"Escalation #{escalation.pk} reassigned for complaint #{escalation.complaint.pk}"
            ),
            metadata={
                "previous_status": previous_status,
                "new_status": escalation.status,
                "previous_level": previous_level,
                "new_level": escalation.escalation_level,
                "previous_assignee_id": getattr(previous_assignee, "pk", None),
                "new_assignee_id": getattr(escalation.assigned_to, "pk", None),
            },
        )

        from notifications.models import Notification
        from notifications.services import NotificationService
        message = f"Escalation for complaint \"{escalation.complaint.title}\" was updated."
        notified_ids = set()
        for recipient in [escalation.created_by, escalation.assigned_to]:
            if recipient is not None and recipient.pk not in notified_ids:
                NotificationService().notify(
                    recipient=recipient,
                    event_type=Notification.EventType.ESCALATION_UPDATED,
                    message=message,
                    related_complaint=escalation.complaint,
                )
                notified_ids.add(recipient.pk)

        return escalation

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _record_review_activity(
        self,
        *,
        actor,
        escalation: Escalation,
        complaint: Complaint,
        action_type,
        summary: str,
        metadata: dict,
    ) -> None:
        if actor is None or not getattr(actor, "is_authenticated", False):
            return
        if actor.role not in (User.Role.REVIEWER, User.Role.ADMIN):
            return
        ReviewerActivity.objects.create(
            actor=actor,
            escalation=escalation,
            complaint=complaint,
            action_type=action_type,
            summary=summary,
            metadata=metadata,
        )

    # ------------------------------------------------------------------
    # Private guards
    # ------------------------------------------------------------------

    def _check_complaint_status(self, complaint: Complaint) -> None:
        """
        Complaint should be UNDER_REVIEW before escalation.
        Warn but don't hard-block if it's in another non-terminal state,
        to allow flexibility for admins.  Hard-block RESOLVED/CLOSED.
        """
        terminal = {
            Complaint.Status.RESOLVED,
            Complaint.Status.CLOSED,
            Complaint.Status.REJECTED,
        }
        if complaint.status in terminal:
            raise EscalationError(
                f"Cannot escalate a complaint that is already "
                f"'{complaint.get_status_display()}'. "
                "Only open complaints may be escalated."
            )

    def _check_no_active_escalation(self, complaint: Complaint) -> None:
        active = Escalation.objects.filter(
            complaint=complaint,
            status__in=[Escalation.Status.PENDING, Escalation.Status.IN_REVIEW],
        ).exists()
        if active:
            raise EscalationError(
                "An active escalation already exists for this complaint. "
                "Resolve or close the existing escalation before creating a new one."
            )

    def _check_assignee_role(self, user) -> None:
        if user.role not in _ASSIGNABLE_ROLES:
            raise EscalationError(
                f"User '{user.email}' cannot be assigned to an escalation. "
                "Only REVIEWER or ADMIN users may be assigned."
            )

    def _check_status_transition(self, current: str, requested: str) -> None:
        allowed = _ALLOWED_TRANSITIONS.get(current, set())
        if requested not in allowed:
            raise EscalationError(
                f"Status transition from '{current}' to '{requested}' is not allowed. "
                f"Allowed from '{current}': "
                + (", ".join(sorted(allowed)) if allowed else "none (terminal state)")
            )

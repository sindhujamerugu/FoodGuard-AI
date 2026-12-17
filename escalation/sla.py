"""
FoodGuard AI — Complaint SLA Monitoring & Automatic Escalation Service.

Evaluates open complaints (`SUBMITTED`, `UNDER_REVIEW`) against their
priority-based SLA deadlines (`effective_sla_deadline`), automatically creating
or advancing `Escalation` records when deadlines are breached while strictly:
- skipping RESOLVED, CLOSED, and REJECTED complaints
- preventing duplicate escalation records on repeated scheduler runs
- assigning each escalation to the next configured REVIEWER/ADMIN authority
- recording full `EscalationHistory` + `ReviewerActivity` + notifications
"""

from datetime import timedelta
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from complaints.models import Complaint, ReviewerActivity
from escalation.models import Escalation, EscalationHistory
from users.models import User

logger = logging.getLogger("foodguard")

_ELIGIBLE_COMPLAINT_STATUSES = [
    Complaint.Status.SUBMITTED,
    Complaint.Status.UNDER_REVIEW,
]

_ACTIVE_ESCALATION_STATUSES = [
    Escalation.Status.PENDING,
    Escalation.Status.IN_REVIEW,
]

_NEXT_LEVEL_MAP = {
    Escalation.Level.LEVEL_1: Escalation.Level.LEVEL_2,
    Escalation.Level.LEVEL_2: Escalation.Level.LEVEL_3,
}


def select_next_authority(level: str, exclude_user_id: int | None = None):
    """
    Pick the next configured active staff authority for an escalation level.
    LEVEL_2/LEVEL_3 prefer ADMIN users; LEVEL_1 prefers REVIEWER users with
    fallback to ADMIN. Avoids `exclude_user_id` when another candidate exists.
    """
    if level in (Escalation.Level.LEVEL_2, Escalation.Level.LEVEL_3):
        preferred_roles = [User.Role.ADMIN, User.Role.REVIEWER]
    else:
        preferred_roles = [User.Role.REVIEWER, User.Role.ADMIN]

    for role in preferred_roles:
        qs = User.objects.filter(is_active=True, role=role).order_by("id")
        if exclude_user_id is not None:
            alt = qs.exclude(pk=exclude_user_id).first()
            if alt is not None:
                return alt
        match = qs.first()
        if match is not None:
            return match

    return None


def process_overdue_complaints(dry_run: bool = False) -> dict:
    """
    Inspect open complaints for SLA breach and create or step-up escalations
    without duplicating active records across repeated runs.
    """
    now = timezone.now()
    step_hours = int(getattr(settings, "SLA_ESCALATION_STEP_HOURS", 24))

    candidates = (
        Complaint.objects
        .filter(status__in=_ELIGIBLE_COMPLAINT_STATUSES)
        .select_related("restaurant")
        .order_by("submitted_at", "id")
    )

    summary = {
        "checked": 0,
        "overdue": 0,
        "escalated": 0,
        "stepped_up": 0,
        "skipped": 0,
        "errors": 0,
        "dry_run": dry_run,
    }

    for complaint in candidates:
        summary["checked"] += 1
        if now <= complaint.effective_sla_deadline:
            summary["skipped"] += 1
            continue

        try:
            with transaction.atomic():
                locked_complaint = (
                    Complaint.objects
                    .select_for_update()
                    .filter(pk=complaint.pk, status__in=_ELIGIBLE_COMPLAINT_STATUSES)
                    .first()
                )
                if locked_complaint is None:
                    summary["skipped"] += 1
                    continue

                deadline = locked_complaint.effective_sla_deadline
                if now <= deadline:
                    summary["skipped"] += 1
                    continue
                if locked_complaint.sla_deadline_at is None and not dry_run:
                    locked_complaint.sla_deadline_at = deadline
                    locked_complaint.save(update_fields=["sla_deadline_at", "updated_at"])
                summary["overdue"] += 1

                active_esc = (
                    Escalation.objects
                    .select_for_update()
                    .filter(
                        complaint=locked_complaint,
                        status__in=_ACTIVE_ESCALATION_STATUSES,
                    )
                    .order_by("-created_at", "-id")
                    .first()
                )

                if active_esc is None:
                    # Do not auto-recreate if an automatic SLA escalation was already created
                    # previously for this complaint (unless reopened manually).
                    already_auto = Escalation.objects.filter(
                        complaint=locked_complaint,
                        is_auto_escalated=True,
                    ).exists()
                    if already_auto:
                        summary["skipped"] += 1
                        continue

                    initial_level = (
                        Escalation.Level.LEVEL_2
                        if locked_complaint.priority == Complaint.Priority.CRITICAL
                        else Escalation.Level.LEVEL_1
                    )
                    authority = select_next_authority(initial_level)
                    reason = (
                        f"Automatic SLA escalation: {locked_complaint.priority} complaint "
                        f"exceeded SLA deadline ({deadline.strftime('%Y-%m-%d %H:%M UTC')})."
                    )

                    if dry_run:
                        summary["escalated"] += 1
                        continue

                    esc = Escalation.objects.create(
                        complaint=locked_complaint,
                        created_by=None,
                        assigned_to=authority,
                        escalation_level=initial_level,
                        reason=reason,
                        original_language=locked_complaint.original_language,
                        status=Escalation.Status.PENDING,
                        is_auto_escalated=True,
                        sla_breached_at=deadline,
                        last_auto_escalated_at=now,
                    )

                    EscalationHistory.objects.create(
                        escalation=esc,
                        actor=authority,
                        action=EscalationHistory.Action.AUTO_ESCALATED,
                        to_level=initial_level,
                        new_assignee=authority,
                        new_status=Escalation.Status.PENDING,
                        reason=reason,
                    )

                    if authority is not None:
                        ReviewerActivity.objects.create(
                            actor=authority,
                            escalation=esc,
                            complaint=locked_complaint,
                            action_type=ReviewerActivity.ActionType.ESCALATION_CREATED,
                            summary=(
                                f"Automatic SLA escalation #{esc.pk} created for overdue "
                                f"complaint #{locked_complaint.pk} ({initial_level})."
                            ),
                            metadata={
                                "complaint_id": locked_complaint.pk,
                                "escalation_level": initial_level,
                                "is_auto_escalated": True,
                                "sla_breached_at": deadline.isoformat(),
                                "assigned_to_id": authority.pk,
                            },
                        )

                    summary["escalated"] += 1
                    _send_auto_escalation_notification(esc, locked_complaint, created=True)
                    continue

                # Active escalation already exists — check whether it is eligible for next-level bump
                next_level = _NEXT_LEVEL_MAP.get(active_esc.escalation_level)
                anchor_time = active_esc.last_auto_escalated_at or active_esc.created_at
                if (
                    next_level is None
                    or now < anchor_time + timedelta(hours=step_hours)
                ):
                    summary["skipped"] += 1
                    continue

                if dry_run:
                    summary["stepped_up"] += 1
                    continue

                prev_level = active_esc.escalation_level
                prev_assignee = active_esc.assigned_to
                next_authority = select_next_authority(
                    next_level, exclude_user_id=getattr(prev_assignee, "pk", None)
                ) or prev_assignee
                reason = (
                    f"Automatic step-up escalation from {prev_level} to {next_level} "
                    f"after unresolved SLA interval."
                )

                active_esc.escalation_level = next_level
                active_esc.assigned_to = next_authority
                active_esc.last_auto_escalated_at = now
                if active_esc.sla_breached_at is None:
                    active_esc.sla_breached_at = deadline
                active_esc.save(
                    update_fields=[
                        "escalation_level",
                        "assigned_to",
                        "last_auto_escalated_at",
                        "sla_breached_at",
                        "updated_at",
                    ]
                )

                EscalationHistory.objects.create(
                    escalation=active_esc,
                    actor=next_authority,
                    action=EscalationHistory.Action.AUTO_ESCALATED,
                    from_level=prev_level,
                    to_level=next_level,
                    previous_assignee=prev_assignee,
                    new_assignee=next_authority,
                    previous_status=active_esc.status,
                    new_status=active_esc.status,
                    reason=reason,
                )

                if next_authority is not None:
                    ReviewerActivity.objects.create(
                        actor=next_authority,
                        escalation=active_esc,
                        complaint=locked_complaint,
                        action_type=ReviewerActivity.ActionType.ESCALATION_UPDATED,
                        summary=(
                            f"Escalation #{active_esc.pk} auto-escalated from {prev_level} "
                            f"to {next_level} for complaint #{locked_complaint.pk}."
                        ),
                        metadata={
                            "previous_level": prev_level,
                            "new_level": next_level,
                            "previous_assignee_id": getattr(prev_assignee, "pk", None),
                            "new_assignee_id": next_authority.pk,
                            "is_auto_escalated": True,
                        },
                    )

                summary["stepped_up"] += 1
                _send_auto_escalation_notification(active_esc, locked_complaint, created=False)

        except Exception:
            logger.exception("Failed SLA escalation processing for complaint_id=%s", complaint.pk)
            summary["errors"] += 1

    return summary


def _send_auto_escalation_notification(
    escalation: Escalation, complaint: Complaint, *, created: bool
) -> None:
    from notifications.models import Notification
    from notifications.services import NotificationService

    svc = NotificationService()
    if created:
        event_type = Notification.EventType.ESCALATION_CREATED
        message = (
            f"SLA breached: Complaint #{complaint.pk} (\"{complaint.title}\") "
            f"was automatically escalated to {escalation.escalation_level}."
        )
    else:
        event_type = Notification.EventType.ESCALATION_UPDATED
        message = (
            f"Escalation #{escalation.pk} for complaint #{complaint.pk} "
            f"auto-escalated to {escalation.escalation_level}."
        )

    if escalation.assigned_to is not None:
        svc.notify(
            recipient=escalation.assigned_to,
            event_type=event_type,
            message=message,
            related_complaint=complaint,
        )
    else:
        svc.notify_reviewers_and_admins(
            event_type=event_type,
            message=message,
            related_complaint=complaint,
        )

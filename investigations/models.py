"""
FoodGuard AI — Investigations & Evidence Traceability Models.

Provides:
- InvestigationReview: independent human findings authored by REVIEWER/ADMIN.
  Its `decision` does NOT mutate `Complaint.status` or bypass ComplaintService.
- InvestigationAuditEvent: application-level append-only audit log capturing
  actor, rolesnapshot, event type, summary, structured non-PII metadata, and
  timestamp across food report, AI analysis, complaint, owner response,
  escalation, and officer workflows.

Append-only guarantee scope:
  Protected at application and ORM levels (model save/delete guards, custom
  QuerySet blocking update()/delete(), Django Admin permissions returning False,
  and no PATCH/PUT/DELETE endpoints). Not cryptographically immutable against
  direct SQL or database superuser modification.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class AppendOnlyQuerySet(models.QuerySet):
    """Block bulk ORM update() and delete() on historical audit/review records."""

    def update(self, **kwargs):
        raise ValidationError(
            "Historical investigation records are append-only and cannot be modified."
        )

    def delete(self):
        raise ValidationError(
            "Historical investigation records are append-only and cannot be deleted."
        )


AppendOnlyManager = models.Manager.from_queryset(AppendOnlyQuerySet)


class InvestigationReview(models.Model):
    """Point-in-time human reviewer finding anchored to a FoodReport."""

    class Decision(models.TextChoices):
        SUBSTANTIATED = "SUBSTANTIATED", "Substantiated"
        REQUIRES_FOLLOW_UP = "REQUIRES_FOLLOW_UP", "Requires Follow-up"
        INCONCLUSIVE = "INCONCLUSIVE", "Inconclusive"
        UNSUBSTANTIATED = "UNSUBSTANTIATED", "Unsubstantiated"

    food_report = models.ForeignKey(
        "food_reports.FoodReport",
        on_delete=models.CASCADE,
        related_name="investigation_reviews",
        verbose_name="food report",
    )
    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="investigation_reviews",
        verbose_name="complaint",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="investigation_reviews",
        verbose_name="reviewer",
    )
    decision = models.CharField(
        max_length=40,
        choices=Decision.choices,
        db_index=True,
        verbose_name="human review decision",
    )
    remarks = models.TextField(verbose_name="reviewer remarks")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AppendOnlyManager()

    class Meta:
        verbose_name = "investigation review"
        verbose_name_plural = "investigation reviews"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["food_report", "-created_at"], name="inv_rev_report_idx"),
            models.Index(fields=["complaint", "-created_at"], name="inv_rev_complaint_idx"),
        ]

    def __str__(self) -> str:
        return f"Review #{self.pk} [{self.decision}] report_id={self.food_report_id}"

    def save(self, *args, **kwargs):
        if self.pk is not None and not self._state.adding:
            raise ValidationError(
                "InvestigationReview records are append-only and cannot be updated."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "InvestigationReview records are append-only and cannot be deleted."
        )


class InvestigationAuditEvent(models.Model):
    """Unified application-level append-only audit log event."""

    class EventType(models.TextChoices):
        REPORT_SUBMITTED = "REPORT_SUBMITTED", "Report Submitted"
        AI_ASSESSMENT_COMPLETED = "AI_ASSESSMENT_COMPLETED", "AI Assessment Completed"
        AI_ASSESSMENT_FAILED = "AI_ASSESSMENT_FAILED", "AI Assessment Failed"
        COMPLAINT_CREATED = "COMPLAINT_CREATED", "Complaint Created"
        COMPLAINT_STATUS_CHANGED = "COMPLAINT_STATUS_CHANGED", "Complaint Status Changed"
        COMPLAINT_PRIORITY_CHANGED = "COMPLAINT_PRIORITY_CHANGED", "Complaint Priority Changed"
        HUMAN_REVIEW_RECORDED = "HUMAN_REVIEW_RECORDED", "Human Review Recorded"
        RESTAURANT_RESPONSE_SUBMITTED = "RESTAURANT_RESPONSE_SUBMITTED", "Restaurant Response Submitted"
        RESTAURANT_RESPONSE_UPDATED = "RESTAURANT_RESPONSE_UPDATED", "Restaurant Response Updated"
        ESCALATION_CREATED = "ESCALATION_CREATED", "Internal Escalation Created"
        ESCALATION_UPDATED = "ESCALATION_UPDATED", "Internal Escalation Updated"
        OFFICER_ASSIGNED = "OFFICER_ASSIGNED", "Officer Assigned"
        OFFICER_ESCALATED = "OFFICER_ESCALATED", "Officer Escalated"
        OFFICER_ASSIGNMENT_HELD = "OFFICER_ASSIGNMENT_HELD", "Officer Assignment Held"
        OFFICER_ASSIGNMENT_RESUMED = "OFFICER_ASSIGNMENT_RESUMED", "Officer Assignment Resumed"
        OFFICER_ASSIGNMENT_UPDATED = "OFFICER_ASSIGNMENT_UPDATED", "Officer Assignment Updated"
        INVESTIGATION_RESOLVED = "INVESTIGATION_RESOLVED", "Investigation Resolved"
        INVESTIGATION_CLOSED = "INVESTIGATION_CLOSED", "Investigation Closed"

    food_report = models.ForeignKey(
        "food_reports.FoodReport",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="audit_events",
        verbose_name="food report",
    )
    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="audit_events",
        verbose_name="complaint",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="investigation_audit_events",
        verbose_name="actor",
    )
    actor_role = models.CharField(
        max_length=32,
        blank=True,
        default="",
        verbose_name="actor role snapshot",
    )
    event_type = models.CharField(
        max_length=50,
        choices=EventType.choices,
        db_index=True,
        verbose_name="event type",
    )
    summary = models.CharField(max_length=255, verbose_name="summary")
    metadata = models.JSONField(default=dict, blank=True, verbose_name="metadata")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AppendOnlyManager()

    class Meta:
        verbose_name = "investigation audit event"
        verbose_name_plural = "investigation audit events"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(food_report__isnull=False) | Q(complaint__isnull=False),
                name="inv_audit_requires_report_or_complaint",
            )
        ]
        indexes = [
            models.Index(fields=["food_report", "created_at"], name="inv_aud_report_idx"),
            models.Index(fields=["complaint", "created_at"], name="inv_aud_complaint_idx"),
        ]

    def __str__(self) -> str:
        return f"Audit #{self.pk} [{self.event_type}] report_id={self.food_report_id} complaint_id={self.complaint_id}"

    def save(self, *args, **kwargs):
        if self.pk is not None and not self._state.adding:
            raise ValidationError(
                "InvestigationAuditEvent records are append-only and cannot be updated."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "InvestigationAuditEvent records are append-only and cannot be deleted."
        )


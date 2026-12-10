from django.conf import settings
from django.db import models


class Notification(models.Model):
    """
    A single in-app notification for one recipient.

    Design principles
    ------------------
    1. Recorded synchronously by the service layer that raises the event —
       no realtime/websocket/queue infrastructure. Clients poll
       GET /api/v1/notifications/.
    2. `related_report` / `related_complaint` are optional deep-link
       targets, SET_NULL on delete so a notification survives its subject
       being removed (it just loses the link).
    3. `message` is plain, human-readable text decided by the raising
       service — this model has no opinion on wording.
    """

    class EventType(models.TextChoices):
        REPORT_SUBMITTED = "REPORT_SUBMITTED", "Report Submitted"
        REPORT_STATUS_CHANGED = "REPORT_STATUS_CHANGED", "Report Status Changed"
        AI_ANALYSIS_COMPLETED = "AI_ANALYSIS_COMPLETED", "AI Analysis Completed"
        COMPLAINT_SUBMITTED = "COMPLAINT_SUBMITTED", "Complaint Submitted"
        COMPLAINT_STATUS_CHANGED = "COMPLAINT_STATUS_CHANGED", "Complaint Status Changed"
        ESCALATION_CREATED = "ESCALATION_CREATED", "Escalation Created"
        ESCALATION_UPDATED = "ESCALATION_UPDATED", "Escalation Updated"
        # ── food_safety_officers prototype events ──────────────────
        OFFICER_ASSIGNED  = "OFFICER_ASSIGNED",  "Officer Assigned (Prototype)"
        OFFICER_ESCALATED = "OFFICER_ESCALATED", "Complaint Escalated to Next Level (Prototype)"
        # ── feedback events ────────────────────────────────────────
        FEEDBACK_SUBMITTED = "FEEDBACK_SUBMITTED", "Feedback Submitted"
        FEEDBACK_APPROVED  = "FEEDBACK_APPROVED",  "Feedback Approved"
        FEEDBACK_REJECTED  = "FEEDBACK_REJECTED",  "Feedback Reviewed"
        # ── restaurant claim events ────────────────────────────────
        RESTAURANT_CLAIM_APPROVED = "RESTAURANT_CLAIM_APPROVED", "Restaurant Claim Approved"
        RESTAURANT_CLAIM_REJECTED = "RESTAURANT_CLAIM_REJECTED", "Restaurant Claim Rejected"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="recipient",
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
        db_index=True,
        verbose_name="event type",
    )

    message = models.TextField(verbose_name="message")

    related_report = models.ForeignKey(
        "food_reports.FoodReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
        verbose_name="related report",
    )

    related_complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
        verbose_name="related complaint",
    )

    is_read = models.BooleanField(default=False, db_index=True, verbose_name="is read")

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "notification"
        verbose_name_plural = "notifications"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read"], name="notif_recipient_read_idx"),
        ]

    def __str__(self) -> str:
        return f"Notification[{self.event_type}] to user_id={self.recipient_id}"


class SMSDeliveryLog(models.Model):
    """
    Audit and idempotency log for SMS notifications dispatched through
    NotificationService.

    Stores masked recipient numbers only (never raw phone numbers in logs)
    and records provider status, response metadata, timestamps, and errors.
    """

    class DeliveryStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        SKIPPED_NO_PHONE = "SKIPPED_NO_PHONE", "Skipped (No Phone)"
        SKIPPED_INVALID_PHONE = "SKIPPED_INVALID_PHONE", "Skipped (Invalid Phone)"
        SKIPPED_UNCONFIGURED = "SKIPPED_UNCONFIGURED", "Skipped (Provider Unconfigured)"

    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.CASCADE,
        related_name="sms_deliveries",
        verbose_name="complaint",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_deliveries",
        verbose_name="recipient",
    )
    event_type = models.CharField(
        max_length=40,
        default="COMPLAINT_RESOLVED",
        db_index=True,
        verbose_name="SMS event type",
    )
    provider = models.CharField(
        max_length=32,
        default="none",
        verbose_name="SMS provider",
    )
    recipient_masked = models.CharField(
        max_length=32,
        blank=True,
        default="",
        verbose_name="masked recipient phone",
    )
    message_body = models.TextField(verbose_name="SMS message body")
    status = models.CharField(
        max_length=30,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
        db_index=True,
        verbose_name="delivery status",
    )
    provider_message_id = models.CharField(
        max_length=128,
        blank=True,
        default="",
        verbose_name="provider message ID",
    )
    provider_response = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="sanitized provider response",
    )
    failure_reason = models.TextField(
        blank=True,
        default="",
        verbose_name="failure reason",
    )
    attempt_count = models.PositiveIntegerField(
        default=0,
        verbose_name="attempt count",
    )
    last_attempt_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="last attempt at",
    )
    sent_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="sent at",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "SMS delivery log"
        verbose_name_plural = "SMS delivery logs"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["complaint", "event_type"],
                name="uniq_sms_delivery_complaint_event",
            )
        ]

    def __str__(self) -> str:
        return f"SMS[{self.event_type}] complaint_id={self.complaint_id} status={self.status}"

from django.contrib import admin

from notifications.models import Notification, SMSDeliveryLog


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "recipient", "event_type", "is_read", "created_at")
    list_filter = ("event_type", "is_read", "created_at")
    search_fields = ("recipient__email", "message")
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)


@admin.register(SMSDeliveryLog)
class SMSDeliveryLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "complaint",
        "event_type",
        "provider",
        "recipient_masked",
        "status",
        "attempt_count",
        "last_attempt_at",
        "sent_at",
    )
    list_filter = ("event_type", "provider", "status", "created_at")
    readonly_fields = (
        "complaint",
        "recipient",
        "event_type",
        "provider",
        "recipient_masked",
        "message_body",
        "status",
        "provider_message_id",
        "provider_response",
        "failure_reason",
        "attempt_count",
        "last_attempt_at",
        "sent_at",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)

from django.contrib import admin

from investigations.models import InvestigationAuditEvent, InvestigationReview


class _ReadOnlyAppendOnlyAdmin(admin.ModelAdmin):
    """Django Admin guard enforcing append-only behavior via UI."""

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(InvestigationReview)
class InvestigationReviewAdmin(_ReadOnlyAppendOnlyAdmin):
    list_display = ("id", "food_report", "complaint", "reviewer", "decision", "created_at")
    list_filter = ("decision", "created_at")
    readonly_fields = ("food_report", "complaint", "reviewer", "decision", "remarks", "created_at")


@admin.register(InvestigationAuditEvent)
class InvestigationAuditEventAdmin(_ReadOnlyAppendOnlyAdmin):
    list_display = ("id", "event_type", "food_report", "complaint", "actor", "actor_role", "created_at")
    list_filter = ("event_type", "actor_role", "created_at")
    readonly_fields = (
        "food_report",
        "complaint",
        "actor",
        "actor_role",
        "event_type",
        "summary",
        "metadata",
        "created_at",
    )


from django.apps import AppConfig


class EscalationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "escalation"
    verbose_name = "Escalation"

    def ready(self) -> None:
        from escalation.scheduler import start_sla_scheduler

        start_sla_scheduler()

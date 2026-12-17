"""
Management command: run_sla_scheduler
=====================================

Runs the FoodGuard AI SLA monitor either once (--once) or continuously in a
foreground loop (--interval N seconds) for deployments or Windows Scheduled Tasks
that prefer a dedicated worker process alongside or instead of the web server's
in-process scheduler thread.

Examples:
    python manage.py run_sla_scheduler --once
    python manage.py run_sla_scheduler --once --dry-run
    python manage.py run_sla_scheduler --interval 60
"""

import time

from django.conf import settings
from django.core.management.base import BaseCommand

from escalation.scheduler import run_sla_cycle


class Command(BaseCommand):
    help = "Run automatic SLA deadline monitoring and escalation checks."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            default=False,
            help="Execute one SLA monitoring cycle and exit.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Preview SLA escalations without persisting changes.",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=int(getattr(settings, "SLA_CHECK_INTERVAL_SECONDS", 60)),
            help="Polling interval in seconds when running continuously.",
        )

    def handle(self, *args, **options):
        once = options["once"]
        dry_run = options["dry_run"]
        interval = max(5, int(options["interval"]))

        if once:
            result = run_sla_cycle(dry_run=dry_run)
            self.stdout.write(self.style.SUCCESS(f"SLA cycle complete: {result}"))
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Starting continuous SLA scheduler (interval={interval}s, dry_run={dry_run}). Press Ctrl+C to stop."
            )
        )
        try:
            while True:
                result = run_sla_cycle(dry_run=dry_run)
                self.stdout.write(f"SLA cycle: {result}")
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("SLA scheduler stopped."))

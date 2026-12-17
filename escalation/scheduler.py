"""
FoodGuard AI — Background SLA Scheduler.

Coordinates periodic execution of both:
1. Prototype officer SLA escalation (`food_safety_officers.services.process_overdue`)
2. Platform complaint SLA escalation (`escalation.sla.process_overdue_complaints`)

Uses a process-wide threading lock and (when connected to PostgreSQL) a
session advisory lock so concurrent web workers or management commands cannot
trigger duplicate escalation cycles at the same time.
"""

import logging
import os
import sys
import threading

from django.conf import settings
from django.db import DatabaseError, connection

logger = logging.getLogger("foodguard")

_ADVISORY_LOCK_KEY = 842901
_cycle_lock = threading.Lock()
_start_lock = threading.Lock()
_scheduler_started = False
_stop_event = threading.Event()
_scheduler_thread: threading.Thread | None = None

_SKIP_COMMANDS = {
    "test",
    "makemigrations",
    "migrate",
    "collectstatic",
    "check",
    "shell",
    "createsuperuser",
    "bootstrap_admin",
    "showmigrations",
    "dbshell",
    "run_sla_scheduler",
    "check_escalation_deadlines",
}


def run_sla_cycle(*, dry_run: bool = False) -> dict:
    """
    Execute one full SLA check across officer assignments and general complaints.
    Thread-safe and PostgreSQL advisory-lock safe.
    """
    from escalation.sla import process_overdue_complaints
    from food_safety_officers.services import process_overdue as process_officer_overdue

    with _cycle_lock:
        advisory_acquired = False
        try:
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_try_advisory_lock(%s)", [_ADVISORY_LOCK_KEY])
                    row = cursor.fetchone()
                    advisory_acquired = bool(row and row[0])
                if not advisory_acquired:
                    return {
                        "skipped_lock_held": True,
                        "officers": None,
                        "complaints": None,
                    }

            officer_summary = process_officer_overdue(dry_run=dry_run)
            complaint_summary = process_overdue_complaints(dry_run=dry_run)
            return {
                "skipped_lock_held": False,
                "officers": officer_summary,
                "complaints": complaint_summary,
            }
        finally:
            if advisory_acquired and connection.vendor == "postgresql":
                try:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT pg_advisory_unlock(%s)", [_ADVISORY_LOCK_KEY])
                except DatabaseError:
                    pass


def _should_autostart() -> bool:
    if not getattr(settings, "ENABLE_SLA_SCHEDULER", True):
        return False

    argv = set(sys.argv)
    if argv & _SKIP_COMMANDS:
        return False

    if "runserver" in sys.argv:
        # Django runserver spawns a watcher parent + RUN_MAIN=true child unless --noreload is set
        return os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv

    # WSGI/ASGI servers (gunicorn, waitress, daphne, etc.)
    return True


def _scheduler_loop(interval_seconds: int) -> None:
    # Brief initial delay so Django startup & migrations finish first
    if _stop_event.wait(timeout=5):
        return

    while not _stop_event.is_set():
        try:
            summary = run_sla_cycle(dry_run=False)
            if not summary.get("skipped_lock_held"):
                logger.info("SLA background check completed: %s", summary)
        except DatabaseError as exc:
            logger.debug("SLA background scheduler waiting for database readiness: %s", exc)
        except Exception:
            logger.exception("Unhandled error in SLA background scheduler loop")

        if _stop_event.wait(timeout=max(10, interval_seconds)):
            break


def start_sla_scheduler() -> bool:
    """
    Start the in-process daemon SLA scheduler if configured and eligible.
    Returns True if a new background thread was started, False otherwise.
    """
    global _scheduler_started, _scheduler_thread

    if not _should_autostart():
        return False

    with _start_lock:
        if _scheduler_started:
            return False
        _stop_event.clear()
        interval = int(getattr(settings, "SLA_CHECK_INTERVAL_SECONDS", 60))
        _scheduler_thread = threading.Thread(
            target=_scheduler_loop,
            args=(interval,),
            name="foodguard-sla-scheduler",
            daemon=True,
        )
        _scheduler_thread.start()
        _scheduler_started = True
        logger.info("Started automatic FoodGuard SLA scheduler (interval=%ss).", interval)
        return True


def stop_sla_scheduler() -> None:
    """Signal the background SLA scheduler thread to stop cleanly."""
    global _scheduler_started
    _stop_event.set()
    with _start_lock:
        _scheduler_started = False

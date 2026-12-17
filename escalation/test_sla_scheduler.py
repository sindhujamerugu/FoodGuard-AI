"""
Phase 2 tests: Priority-based SLA deadlines, automatic escalation, duplicate
prevention, reassignment/resolution/closure history, excluded terminal states
(RESOLVED/CLOSED/REJECTED), and repeated scheduler execution.
"""

from datetime import timedelta
import io
import os
import tempfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from PIL import Image as PilImage
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from complaints.models import Complaint
from complaints.services import ComplaintService
from escalation.models import Escalation, EscalationHistory
from escalation.scheduler import _should_autostart, run_sla_cycle, start_sla_scheduler, stop_sla_scheduler
from escalation.sla import process_overdue_complaints
from food_reports.models import FoodReport
from food_safety_officers.models import (
    EscalationEvent,
    EscalationLevel,
    OfficerComplaintAssignment,
    PrototypeOfficer,
    RestaurantOfficerMapping,
)
from food_safety_officers.services import assign_complaint, process_overdue as process_officer_overdue
from restaurants.models import Restaurant
from users.models import User

TEMP_MEDIA = tempfile.mkdtemp()
_counter = [0]


def make_user(role=User.Role.CUSTOMER) -> User:
    _counter[0] += 1
    return User.objects.create_user(
        email=f"sla_u{_counter[0]}@example.com",
        password="StrongPass99!",
        first_name="SLA",
        last_name=f"User{_counter[0]}",
        role=role,
    )


def auth(user) -> dict:
    return {"HTTP_AUTHORIZATION": f"Bearer {str(RefreshToken.for_user(user).access_token)}"}


def make_png() -> SimpleUploadedFile:
    buf = io.BytesIO()
    PilImage.new("RGB", (10, 10)).save(buf, format="PNG")
    return SimpleUploadedFile("img.png", buf.getvalue(), content_type="image/png")


def make_complaint(customer, restaurant, *, priority=Complaint.Priority.LOW, status_val=Complaint.Status.SUBMITTED, submitted_at=None) -> Complaint:
    report = FoodReport.objects.create(
        customer=customer,
        restaurant=restaurant,
        title="SLA Test Report",
        description="Testing SLA escalation",
        status=FoodReport.Status.SUBMITTED,
    )
    report.image.save("sla.png", make_png(), save=True)
    complaint = ComplaintService().create(
        food_report=report,
        requesting_user=customer,
        title="SLA Test Complaint",
        description="Complaint for SLA testing",
        category=Complaint.Category.SPOILAGE,
    )
    if submitted_at is not None or priority != Complaint.Priority.LOW or status_val != Complaint.Status.SUBMITTED:
        update_fields = []
        if submitted_at is not None:
            Complaint.objects.filter(pk=complaint.pk).update(submitted_at=submitted_at)
            complaint.submitted_at = submitted_at
        if priority != complaint.priority:
            complaint = ComplaintService().update(complaint, {"priority": priority}, requesting_user=None)
        if status_val != complaint.status:
            complaint.status = status_val
            complaint.save(update_fields=["status"])
    return complaint


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class TestSlaMonitoringAndEscalation(APITestCase):
    def setUp(self):
        self.customer = make_user(User.Role.CUSTOMER)
        self.reviewer = make_user(User.Role.REVIEWER)
        self.reviewer_2 = make_user(User.Role.REVIEWER)
        self.admin_user = make_user(User.Role.ADMIN)
        self.restaurant = Restaurant.objects.create(
            name="SLA Kitchen",
            address="100 Main St",
            city="Hyderabad",
            state="Telangana",
            pincode="500001",
            is_active=True,
        )

    def test_01_priority_sla_deadlines_and_recalculation_on_priority_change(self):
        complaint = make_complaint(self.customer, self.restaurant)
        # Default LOW -> 120h
        low_hours = round((complaint.sla_deadline_at - complaint.submitted_at).total_seconds() / 3600)
        self.assertEqual(low_hours, 120)

        # Updating priority to CRITICAL tightens SLA to 12h
        updated = ComplaintService().update(
            complaint,
            {"priority": Complaint.Priority.CRITICAL},
            requesting_user=self.reviewer,
        )
        crit_hours = round((updated.sla_deadline_at - updated.submitted_at).total_seconds() / 3600)
        self.assertEqual(crit_hours, 12)
        self.assertEqual(updated.sla_status, "ON_TRACK")

    def test_02_overdue_complaint_auto_escalated_once_without_duplicates_on_repeated_runs(self):
        old_time = timezone.now() - timedelta(hours=30)
        complaint = make_complaint(
            self.customer,
            self.restaurant,
            priority=Complaint.Priority.HIGH,  # 24h SLA -> overdue
            submitted_at=old_time,
        )
        Complaint.objects.filter(pk=complaint.pk).update(
            sla_deadline_at=old_time + timedelta(hours=24)
        )

        # Run 1 creates exactly 1 escalation
        s1 = run_sla_cycle(dry_run=False)
        self.assertEqual(s1["complaints"]["escalated"], 1)
        self.assertEqual(Escalation.objects.filter(complaint=complaint).count(), 1)
        esc = Escalation.objects.get(complaint=complaint)
        self.assertTrue(esc.is_auto_escalated)
        self.assertIsNotNone(esc.sla_breached_at)
        self.assertIsNotNone(esc.assigned_to)
        self.assertEqual(esc.history.count(), 1)
        self.assertEqual(esc.history.first().action, EscalationHistory.Action.AUTO_ESCALATED)

        # Repeated runs 2 and 3 MUST NOT create duplicate escalations or duplicate history
        s2 = run_sla_cycle(dry_run=False)
        s3 = run_sla_cycle(dry_run=False)
        self.assertEqual(s2["complaints"]["escalated"], 0)
        self.assertEqual(s2["complaints"]["stepped_up"], 0)
        self.assertEqual(s3["complaints"]["escalated"], 0)
        self.assertEqual(Escalation.objects.filter(complaint=complaint).count(), 1)
        self.assertEqual(esc.history.count(), 1)

    def test_03_step_up_escalation_after_interval_records_previous_and_new_authority(self):
        old_time = timezone.now() - timedelta(hours=40)
        complaint = make_complaint(self.customer, self.restaurant, priority=Complaint.Priority.HIGH, submitted_at=old_time)
        Complaint.objects.filter(pk=complaint.pk).update(sla_deadline_at=old_time + timedelta(hours=24))

        process_overdue_complaints()
        esc = Escalation.objects.get(complaint=complaint)
        self.assertEqual(esc.escalation_level, Escalation.Level.LEVEL_1)

        # Simulate elapsed step interval (25h ago)
        Escalation.objects.filter(pk=esc.pk).update(
            last_auto_escalated_at=timezone.now() - timedelta(hours=25)
        )
        s_step = process_overdue_complaints()
        self.assertEqual(s_step["stepped_up"], 1)

        esc.refresh_from_db()
        self.assertEqual(esc.escalation_level, Escalation.Level.LEVEL_2)
        self.assertEqual(esc.history.count(), 2)
        latest = esc.history.order_by("-created_at", "-id").first()
        self.assertEqual(latest.from_level, Escalation.Level.LEVEL_1)
        self.assertEqual(latest.to_level, Escalation.Level.LEVEL_2)
        self.assertEqual(latest.new_assignee_id, esc.assigned_to_id)

    def test_04_resolved_closed_rejected_complaints_are_never_escalated(self):
        old_time = timezone.now() - timedelta(hours=200)
        for st in (Complaint.Status.RESOLVED, Complaint.Status.CLOSED, Complaint.Status.REJECTED):
            c = make_complaint(self.customer, self.restaurant, priority=Complaint.Priority.CRITICAL, status_val=st, submitted_at=old_time)
            Complaint.objects.filter(pk=c.pk).update(sla_deadline_at=old_time + timedelta(hours=12))

        summary = process_overdue_complaints()
        self.assertEqual(summary["escalated"], 0)
        self.assertEqual(Escalation.objects.count(), 0)

    def test_05_officer_assignment_skips_rejected_and_prevents_duplicate_events(self):
        lvl1 = EscalationLevel.objects.create(name="L1", code="L1", order=1, is_enabled=True, response_deadline_days=0)
        lvl2 = EscalationLevel.objects.create(name="L2", code="L2", order=2, is_enabled=True, response_deadline_days=0)
        off1 = PrototypeOfficer.objects.create(user=self.reviewer, level=lvl1, designation="Off 1", jurisdiction="J1")
        off2 = PrototypeOfficer.objects.create(user=self.admin_user, level=lvl2, designation="Off 2", jurisdiction="J2")
        RestaurantOfficerMapping.objects.create(restaurant=self.restaurant, level_1_officer=off1)

        c_rejected = make_complaint(self.customer, self.restaurant)
        assign_complaint(c_rejected)
        c_rejected.status = Complaint.Status.REJECTED
        c_rejected.save(update_fields=["status"])

        c_active = make_complaint(self.customer, self.restaurant)
        a_active = assign_complaint(c_active)
        a_active.deadline_at = timezone.now() - timedelta(hours=1)
        a_active.save(update_fields=["deadline_at"])

        # Run 1 escalates active -> L2, ignores REJECTED
        process_officer_overdue()
        self.assertEqual(EscalationEvent.objects.filter(complaint=c_rejected).count(), 1)  # only initial assignment
        self.assertEqual(EscalationEvent.objects.filter(complaint=c_active, to_level=lvl2).count(), 1)

        # Force L2 past deadline and run multiple times -> final-level event emitted at most ONCE
        a2 = OfficerComplaintAssignment.objects.get(complaint=c_active, level=lvl2)
        a2.deadline_at = timezone.now() - timedelta(hours=1)
        a2.save(update_fields=["deadline_at"])

        process_officer_overdue()
        process_officer_overdue()
        final_events = EscalationEvent.objects.filter(complaint=c_active, from_level=lvl2, to_level=lvl2)
        self.assertEqual(final_events.count(), 1)

    def test_06_reviewer_reassignment_resolution_closure_records_full_history(self):
        complaint = make_complaint(self.customer, self.restaurant, status_val=Complaint.Status.UNDER_REVIEW)
        create_resp = self.client.post(
            "/api/v1/escalations/",
            {
                "complaint": complaint.pk,
                "escalation_level": Escalation.Level.LEVEL_1,
                "reason": "Needs senior safety review.",
                "assigned_to": self.reviewer.pk,
            },
            format="json",
            **auth(self.reviewer),
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        esc_id = create_resp.json()["id"]

        # Reassign to reviewer_2 and mark IN_REVIEW
        reassign_resp = self.client.patch(
            f"/api/v1/escalations/{esc_id}/",
            {"assigned_to": self.reviewer_2.pk, "status": Escalation.Status.IN_REVIEW},
            format="json",
            **auth(self.admin_user),
        )
        self.assertEqual(reassign_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reassign_resp.json()["assigned_to"]["id"], self.reviewer_2.pk)

        # Resolve and close
        resolve_resp = self.client.patch(
            f"/api/v1/escalations/{esc_id}/",
            {"status": Escalation.Status.RESOLVED, "resolution_notes": "Inspection completed."},
            format="json",
            **auth(self.reviewer_2),
        )
        self.assertEqual(resolve_resp.status_code, status.HTTP_200_OK)

        close_resp = self.client.patch(
            f"/api/v1/escalations/{esc_id}/",
            {"status": Escalation.Status.CLOSED},
            format="json",
            **auth(self.admin_user),
        )
        self.assertEqual(close_resp.status_code, status.HTTP_200_OK)
        history = close_resp.json()["history"]
        self.assertEqual(len(history), 4)
        self.assertEqual([h["action"] for h in history], ["CREATED", "STATUS_CHANGED", "RESOLVED", "CLOSED"])
        self.assertEqual(history[1]["previous_assignee"]["id"], self.reviewer.pk)
        self.assertEqual(history[1]["new_assignee"]["id"], self.reviewer_2.pk)

    def test_07_sla_trigger_and_staff_endpoints_enforce_reviewer_admin_rbac(self):
        r_cust = self.client.post("/api/v1/escalations/run-sla-check/", **auth(self.customer))
        self.assertEqual(r_cust.status_code, status.HTTP_403_FORBIDDEN)

        r_staff_cust = self.client.get("/api/v1/auth/staff/", **auth(self.customer))
        self.assertEqual(r_staff_cust.status_code, status.HTTP_403_FORBIDDEN)

        r_rev = self.client.post("/api/v1/escalations/run-sla-check/", **auth(self.reviewer))
        self.assertEqual(r_rev.status_code, status.HTTP_200_OK)
        self.assertIn("complaints", r_rev.json())

        r_staff = self.client.get("/api/v1/auth/staff/", **auth(self.reviewer))
        self.assertEqual(r_staff.status_code, status.HTTP_200_OK)
        roles = {u["role"] for u in r_staff.json()}
        self.assertTrue(roles.issubset({User.Role.REVIEWER, User.Role.ADMIN}))

    def test_08_management_command_and_scheduler_autostart_guards(self):
        out = io.StringIO()
        call_command("run_sla_scheduler", "--once", stdout=out)
        self.assertIn("SLA cycle complete", out.getvalue())

        # During test argv, _should_autostart must be False
        self.assertFalse(_should_autostart())
        # Under runserver RUN_MAIN=true, _should_autostart returns True when enabled
        with patch("sys.argv", ["manage.py", "runserver"]), patch.dict(os.environ, {"RUN_MAIN": "true"}):
            self.assertTrue(_should_autostart())
            with override_settings(SLA_CHECK_INTERVAL_SECONDS=3600):
                started = start_sla_scheduler()
                self.assertTrue(started)
                stop_sla_scheduler()

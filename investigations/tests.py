"""
Stage B Backend Tests — Investigations & Evidence Traceability Workspace.
"""

import io
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image as PilImage
from rest_framework import status
from rest_framework.test import APITestCase

from ai_analysis import services as ai_services
from ai_analysis.models import AIAnalysis
from ai_analysis.services import AIAnalysisService
from complaints.models import Complaint, ComplaintResponse
from escalation.models import Escalation
from food_reports.models import FoodReport
from food_reports.services import FoodReportSubmissionService
from food_safety_officers.models import (
    EscalationEvent,
    EscalationLevel,
    PrototypeOfficer,
    RestaurantOfficerMapping,
)
from food_safety_officers.services import assign_complaint, escalate_assignment
from investigations.models import InvestigationAuditEvent, InvestigationReview
from restaurants.models import Restaurant
from users.models import User

TEMP_MEDIA = tempfile.mkdtemp()
_NO_MODEL_HERE = __import__("pathlib").Path(tempfile.mkdtemp()) / "no_model_here" / "model.pt"


def _make_png() -> SimpleUploadedFile:
    buf = io.BytesIO()
    PilImage.new("RGB", (16, 16), color=(20, 120, 60)).save(buf, format="PNG")
    return SimpleUploadedFile("evidence.png", buf.getvalue(), content_type="image/png")


def _make_user(email: str, role: str) -> User:
    return User.objects.create_user(
        email=email,
        password="StrongPassword123!",
        first_name=role.title(),
        last_name="User",
        role=role,
    )


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class TestInvestigationWorkspaceAPI(APITestCase):

    def setUp(self):
        self.customer = _make_user("inv_cust@test.com", User.Role.CUSTOMER)
        self.owner = _make_user("inv_owner@test.com", User.Role.RESTAURANT_USER)
        self.reviewer = _make_user("inv_rev@test.com", User.Role.REVIEWER)
        self.admin = _make_user("inv_admin@test.com", User.Role.ADMIN)

        self.restaurant = Restaurant.objects.create(
            name="Trace Bistro",
            address="10 Main St",
            city="Hyderabad",
            state="Telangana",
            pincode="500001",
            owner=self.owner,
            is_verified=True,
        )

        self.l1 = EscalationLevel.objects.create(
            name="Level 1", code="INV_L1", order=1, is_enabled=True, response_deadline_days=2
        )
        self.l2 = EscalationLevel.objects.create(
            name="Level 2", code="INV_L2", order=2, is_enabled=True, response_deadline_days=3
        )
        self.officer1 = PrototypeOfficer.objects.create(
            user=self.reviewer, level=self.l1, designation="L1 Officer", jurisdiction="Zone A"
        )
        self.officer2 = PrototypeOfficer.objects.create(
            user=self.admin, level=self.l2, designation="L2 Officer", jurisdiction="City"
        )
        RestaurantOfficerMapping.objects.create(
            restaurant=self.restaurant, level_1_officer=self.officer1
        )

        self.report = FoodReport.objects.create(
            customer=self.customer,
            restaurant=self.restaurant,
            title="Mold found on bread",
            description="Visible green spots inside packaged loaf.",
            image=_make_png(),
            status=FoodReport.Status.DRAFT,
        )

    def test_permissions_matrix_enforced(self):
        url_report = f"/api/v1/investigations/reports/{self.report.pk}/"
        url_review = f"/api/v1/investigations/reports/{self.report.pk}/reviews/"

        self.assertEqual(self.client.get(url_report).status_code, status.HTTP_401_UNAUTHORIZED)

        for user in (self.customer, self.owner):
            self.client.force_authenticate(user=user)
            self.assertEqual(self.client.get(url_report).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(
                self.client.post(
                    url_review,
                    {"decision": "SUBSTANTIATED", "remarks": "Blocked"},
                    format="json",
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        for user in (self.reviewer, self.admin):
            self.client.force_authenticate(user=user)
            self.assertEqual(self.client.get(url_report).status_code, status.HTTP_200_OK)

    def test_submission_timestamp_vs_legacy_null_and_draft(self):
        # Draft report has null submitted_at
        self.client.force_authenticate(user=self.reviewer)
        draft_data = self.client.get(f"/api/v1/investigations/reports/{self.report.pk}/").json()
        self.assertIsNone(draft_data["original_evidence"]["report_submitted_at"])
        self.assertEqual(draft_data["original_evidence"]["submitted_at_status"], "not_submitted_draft")

        # Submitting sets submitted_at + REPORT_SUBMITTED audit event atomically
        FoodReportSubmissionService(self.report, self.customer).submit()
        self.report.refresh_from_db()
        self.assertIsNotNone(self.report.submitted_at)

        sub_data = self.client.get(f"/api/v1/investigations/reports/{self.report.pk}/").json()
        self.assertEqual(sub_data["original_evidence"]["submitted_at_status"], "recorded")
        self.assertIsNotNone(sub_data["original_evidence"]["report_submitted_at"])

        # Legacy submitted report without submitted_at stays unavailable without fabrication
        legacy_report = FoodReport.objects.create(
            customer=self.customer,
            restaurant=self.restaurant,
            title="Legacy report",
            description="Pre-tracking submitted report",
            image=_make_png(),
            status=FoodReport.Status.SUBMITTED,
        )
        legacy_data = self.client.get(f"/api/v1/investigations/reports/{legacy_report.pk}/").json()
        self.assertIsNone(legacy_data["original_evidence"]["report_submitted_at"])
        self.assertEqual(legacy_data["original_evidence"]["submitted_at_status"], "unavailable_legacy_record")

    def test_missing_ai_complaint_escalation_and_404_handled_safely(self):
        self.client.force_authenticate(user=self.reviewer)
        self.assertEqual(
            self.client.get("/api/v1/investigations/reports/999999/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get("/api/v1/investigations/complaints/999999/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        data = self.client.get(f"/api/v1/investigations/reports/{self.report.pk}/").json()
        self.assertFalse(data["ai_assessment"]["available"])
        self.assertIsNone(data["complaint"])
        self.assertEqual(data["escalations"]["internal_escalations"], [])
        self.assertIsNone(data["escalations"]["officer_assignment"])
        self.assertEqual(data["final_resolution"]["accountability_source"], "no_complaint")

    def test_human_review_independent_from_complaint_status_and_original_evidence_preserved(self):
        FoodReportSubmissionService(self.report, self.customer).submit()
        self.client.force_authenticate(user=self.customer)
        c_resp = self.client.post(
            "/api/v1/complaints/",
            {
                "food_report": self.report.pk,
                "title": "Moldy loaf complaint",
                "description": "Mold observed immediately upon opening.",
                "category": Complaint.Category.SPOILAGE,
            },
            format="json",
        )
        self.assertEqual(c_resp.status_code, status.HTTP_201_CREATED)
        complaint_id = c_resp.json()["id"]

        self.client.force_authenticate(user=self.reviewer)
        r_resp = self.client.post(
            f"/api/v1/investigations/reports/{self.report.pk}/reviews/",
            {
                "decision": InvestigationReview.Decision.SUBSTANTIATED,
                "remarks": "Photo evidence clearly matches complaint.",
                "complaint_id": complaint_id,
            },
            format="json",
        )
        self.assertEqual(r_resp.status_code, status.HTTP_201_CREATED)

        complaint = Complaint.objects.get(pk=complaint_id)
        self.report.refresh_from_db()
        self.assertEqual(complaint.status, Complaint.Status.SUBMITTED)
        self.assertEqual(self.report.description, "Visible green spots inside packaged loaf.")

    def test_append_only_guards_on_reviews_and_audit_events(self):
        rev = InvestigationReview.objects.create(
            food_report=self.report,
            reviewer=self.reviewer,
            decision=InvestigationReview.Decision.INCONCLUSIVE,
            remarks="Needs closer inspection.",
        )
        evt = InvestigationAuditEvent.objects.create(
            food_report=self.report,
            actor=self.reviewer,
            actor_role=User.Role.REVIEWER,
            event_type=InvestigationAuditEvent.EventType.HUMAN_REVIEW_RECORDED,
            summary="Human review logged.",
        )

        with self.assertRaises(ValidationError):
            rev.remarks = "Tampered"
            rev.save()
        with self.assertRaises(ValidationError):
            rev.delete()
        with self.assertRaises(ValidationError):
            InvestigationReview.objects.filter(pk=rev.pk).update(remarks="Bulk tamper")
        with self.assertRaises(ValidationError):
            InvestigationReview.objects.filter(pk=rev.pk).delete()

        with self.assertRaises(ValidationError):
            evt.summary = "Tampered"
            evt.save()
        with self.assertRaises(ValidationError):
            evt.delete()
        with self.assertRaises(ValidationError):
            InvestigationAuditEvent.objects.filter(pk=evt.pk).update(summary="Bulk tamper")

    def test_full_traceability_timeline_dedup_resolution_accountability_and_query_count(self):
        FoodReportSubmissionService(self.report, self.customer).submit()

        with patch.multiple(
            ai_services,
            _MODEL_PT=_NO_MODEL_HERE,
            _LABEL_MAP=_NO_MODEL_HERE.with_name("label_map.json"),
        ):
            AIAnalysisService().analyze_food_report(self.report, triggered_by=self.customer)

        self.client.force_authenticate(user=self.customer)
        c_resp = self.client.post(
            "/api/v1/complaints/",
            {
                "food_report": self.report.pk,
                "title": "Moldy bread issue",
                "description": "Mold observed upon purchase.",
                "category": Complaint.Category.SPOILAGE,
            },
            format="json",
        )
        complaint_id = c_resp.json()["id"]

        # Owner response via owner portal
        self.client.force_authenticate(user=self.owner)
        self.assertEqual(
            self.client.post(
                f"/api/v1/restaurant-complaints/{complaint_id}/respond/",
                {"response_text": "We withdrew this batch immediately."},
                format="json",
            ).status_code,
            status.HTTP_201_CREATED,
        )

        # Reviewer moves UNDER_REVIEW -> records human review -> escalates officer -> resolves -> admin closes
        self.client.force_authenticate(user=self.reviewer)
        self.assertEqual(
            self.client.patch(
                f"/api/v1/complaints/{complaint_id}/",
                {"status": Complaint.Status.UNDER_REVIEW, "priority": Complaint.Priority.HIGH},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.client.post(
            f"/api/v1/investigations/reports/{self.report.pk}/reviews/",
            {"decision": InvestigationReview.Decision.SUBSTANTIATED, "remarks": "Confirmed."},
            format="json",
        )

        complaint = Complaint.objects.get(pk=complaint_id)
        assignment = complaint.officer_assignments.first()
        escalate_assignment(assignment, reason="Escalating for verification", performed_by=self.admin)

        self.assertEqual(
            self.client.patch(
                f"/api/v1/complaints/{complaint_id}/",
                {"status": Complaint.Status.RESOLVED, "resolution_notes": "Batch recalled."},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )

        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.patch(
                f"/api/v1/complaints/{complaint_id}/",
                {"status": Complaint.Status.CLOSED},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )

        # Fetch by complaint endpoint and verify bounded query count, no dedup duplicates, accountability
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        self.client.force_authenticate(user=self.reviewer)
        with CaptureQueriesContext(connection) as queries:
            resp = self.client.get(f"/api/v1/investigations/complaints/{complaint_id}/")
        self.assertLessEqual(len(queries), 18)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        payload = resp.json()

        # Accountability points to reviewer who resolved (not admin who closed or officer L2)
        self.assertTrue(payload["final_resolution"]["is_resolved"])
        self.assertEqual(payload["final_resolution"]["final_status"], Complaint.Status.CLOSED)
        self.assertEqual(payload["final_resolution"]["resolved_by"]["id"], self.reviewer.pk)
        self.assertEqual(payload["final_resolution"]["accountability_source"], "explicit_complaint_resolved_by")

        # Timeline sorted chronologically and deduplicated cleanly
        timeline = payload["timeline"]
        event_types = [e["event_type"] for e in timeline]
        self.assertEqual(event_types.count("REPORT_SUBMITTED"), 1)
        self.assertEqual(event_types.count("COMPLAINT_CREATED"), 1)
        self.assertEqual(event_types.count("RESTAURANT_RESPONSE_SUBMITTED"), 1)
        self.assertEqual(event_types.count("INVESTIGATION_RESOLVED"), 1)
        self.assertEqual(event_types.count("INVESTIGATION_CLOSED"), 1)
        self.assertIn("OFFICER_ASSIGNED", event_types)
        self.assertIn("OFFICER_ESCALATED", event_types)

        timestamps = [e["timestamp"] for e in timeline]
        self.assertEqual(timestamps, sorted(timestamps))

    def test_legacy_resolved_complaint_does_not_infer_resolved_by_from_officer(self):
        legacy_report = FoodReport.objects.create(
            customer=self.customer,
            restaurant=self.restaurant,
            title="Legacy closed report",
            description="Old report",
            image=_make_png(),
            status=FoodReport.Status.RESOLVED,
        )
        legacy_complaint = Complaint.objects.create(
            food_report=legacy_report,
            customer=self.customer,
            restaurant=self.restaurant,
            title="Legacy complaint",
            description="Old complaint",
            category=Complaint.Category.HYGIENE,
            status=Complaint.Status.RESOLVED,
            resolved_at=timezone.now() - timedelta(days=1),
            resolved_by=None,
        )
        assign_complaint(legacy_complaint)
        Escalation.objects.create(
            complaint=legacy_complaint,
            created_by=self.reviewer,
            assigned_to=self.admin,
            escalation_level=Escalation.Level.LEVEL_1,
            reason="Legacy internal escalation",
            status=Escalation.Status.RESOLVED,
            resolved_at=timezone.now(),
        )

        self.client.force_authenticate(user=self.reviewer)
        data = self.client.get(f"/api/v1/investigations/complaints/{legacy_complaint.pk}/").json()
        self.assertTrue(data["final_resolution"]["is_resolved"])
        self.assertIsNone(data["final_resolution"]["resolved_by"])
        self.assertEqual(data["final_resolution"]["accountability_source"], "unavailable_legacy_record")

        # Verify legacy timeline events are flagged reconstructed
        self.assertTrue(all(e["is_reconstructed"] for e in data["timeline"] if e["event_type"] != "OFFICER_ASSIGNED"))

    def test_rollback_atomicity_when_audit_event_fails(self):
        FoodReportSubmissionService(self.report, self.customer).submit()
        self.client.force_authenticate(user=self.customer)
        c_resp = self.client.post(
            "/api/v1/complaints/",
            {
                "food_report": self.report.pk,
                "title": "Rollback test",
                "description": "Testing transaction boundary.",
                "category": Complaint.Category.OTHER,
            },
            format="json",
        )
        complaint_id = c_resp.json()["id"]

        with patch(
            "investigations.services.InvestigationAuditService.record_event",
            side_effect=RuntimeError("Simulated audit write failure"),
        ):
            self.client.force_authenticate(user=self.reviewer)
            with self.assertRaises(RuntimeError):
                self.client.patch(
                    f"/api/v1/complaints/{complaint_id}/",
                    {"status": Complaint.Status.UNDER_REVIEW},
                    format="json",
                )

        complaint = Complaint.objects.get(pk=complaint_id)
        self.assertEqual(complaint.status, Complaint.Status.SUBMITTED)

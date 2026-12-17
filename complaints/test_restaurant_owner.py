"""
Phase 1 tests: Verified restaurant owner complaint access, response &
corrective-action submission, privacy/GPS protection, and notification flow.
"""

import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image as PilImage
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from complaints.models import Complaint, ComplaintInvestigation, ComplaintResponse, ReviewerActivity
from food_reports.models import FoodReport
from notifications.models import Notification
from restaurants.models import Restaurant
from users.models import User

TEMP_MEDIA = tempfile.mkdtemp()

_counter = [0]


def make_user(role=User.Role.CUSTOMER, lang=User.Language.ENGLISH) -> User:
    _counter[0] += 1
    return User.objects.create_user(
        email=f"ro_test_{_counter[0]}@example.com",
        password="StrongPass99!",
        first_name="Owner",
        last_name=f"User{_counter[0]}",
        role=role,
        preferred_language=lang,
    )


def auth(user) -> dict:
    return {
        "HTTP_AUTHORIZATION": f"Bearer {str(RefreshToken.for_user(user).access_token)}"
    }


def make_png_upload() -> SimpleUploadedFile:
    buf = io.BytesIO()
    PilImage.new("RGB", (10, 10)).save(buf, format="PNG")
    return SimpleUploadedFile("img.png", buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class TestRestaurantOwnerComplaintFlow(APITestCase):
    def setUp(self):
        self.customer = make_user(User.Role.CUSTOMER)
        self.reviewer = make_user(User.Role.REVIEWER)
        self.admin_user = make_user(User.Role.ADMIN)
        self.owner = make_user(User.Role.RESTAURANT_USER)
        self.other_owner = make_user(User.Role.RESTAURANT_USER)

        self.verified_restaurant = Restaurant.objects.create(
            name="Verified Bistro",
            address="10 Anna Salai",
            city="Chennai",
            state="Tamil Nadu",
            pincode="600002",
            owner=self.owner,
            is_active=True,
            is_verified=True,
        )
        self.unverified_restaurant = Restaurant.objects.create(
            name="Unverified Cafe",
            address="20 MG Rd",
            city="Bengaluru",
            state="Karnataka",
            pincode="560001",
            owner=self.owner,
            is_active=True,
            is_verified=False,
        )
        self.other_restaurant = Restaurant.objects.create(
            name="Other Palace",
            address="30 Banjara Hills",
            city="Hyderabad",
            state="Telangana",
            pincode="500034",
            owner=self.other_owner,
            is_active=True,
            is_verified=True,
        )

        self.report_verified = FoodReport.objects.create(
            customer=self.customer,
            restaurant=self.verified_restaurant,
            title="Spoiled Paneer",
            description="Paneer smelled sour",
            status=FoodReport.Status.SUBMITTED,
            location_lat="13.082680",
            location_lng="80.270718",
        )
        self.report_verified.image.save("v.png", make_png_upload(), save=True)
        self.complaint_verified = Complaint.objects.create(
            food_report=self.report_verified,
            customer=self.customer,
            restaurant=self.verified_restaurant,
            title="Sour Paneer Dish",
            description="Paneer was spoiled when served.",
            category=Complaint.Category.SPOILAGE,
            original_language="en",
            status=Complaint.Status.UNDER_REVIEW,
            priority=Complaint.Priority.HIGH,
        )
        ComplaintInvestigation.objects.create(
            complaint=self.complaint_verified,
            investigator=self.reviewer,
            assigned_reviewer=self.reviewer,
            status=ComplaintInvestigation.Status.IN_PROGRESS,
            findings="Confidential reviewer findings",
            observations="Internal inspector observations",
            evidence_review_notes="Internal photo notes",
        )

        self.report_unverified = FoodReport.objects.create(
            customer=self.customer,
            restaurant=self.unverified_restaurant,
            title="Stale Bread",
            description="Stale bread",
            status=FoodReport.Status.SUBMITTED,
        )
        self.report_unverified.image.save("u.png", make_png_upload(), save=True)
        self.complaint_unverified = Complaint.objects.create(
            food_report=self.report_unverified,
            customer=self.customer,
            restaurant=self.unverified_restaurant,
            title="Stale Bread Complaint",
            description="Bread was stale.",
            category=Complaint.Category.FOOD_QUALITY,
            original_language="en",
        )

        self.report_other = FoodReport.objects.create(
            customer=self.customer,
            restaurant=self.other_restaurant,
            title="Cold Soup",
            description="Cold soup",
            status=FoodReport.Status.SUBMITTED,
        )
        self.report_other.image.save("o.png", make_png_upload(), save=True)
        self.complaint_other = Complaint.objects.create(
            food_report=self.report_other,
            customer=self.customer,
            restaurant=self.other_restaurant,
            title="Other Restaurant Complaint",
            description="Not my restaurant.",
            category=Complaint.Category.OTHER,
            original_language="en",
        )

    def test_01_list_returns_only_verified_owned_restaurant_complaints(self):
        resp = self.client.get("/api/v1/complaints/", **auth(self.owner))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in resp.json()]
        self.assertEqual(ids, [self.complaint_verified.pk])

    def test_02_detail_hides_customer_pii_gps_and_investigation_notes(self):
        resp = self.client.get(
            f"/api/v1/complaints/{self.complaint_verified.pk}/",
            **auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertEqual(data["id"], self.complaint_verified.pk)
        self.assertEqual(data["priority"], Complaint.Priority.HIGH)
        self.assertNotIn("customer", data)
        self.assertNotIn("rejected_by", data)
        serialized = str(data)
        self.assertNotIn("13.082680", serialized)
        self.assertNotIn("80.270718", serialized)
        self.assertNotIn("Confidential reviewer findings", serialized)
        self.assertNotIn("Internal inspector observations", serialized)
        self.assertNotIn(self.customer.email, serialized)

    def test_03_owner_cannot_view_unverified_or_other_restaurant_complaint(self):
        r1 = self.client.get(
            f"/api/v1/complaints/{self.complaint_unverified.pk}/",
            **auth(self.owner),
        )
        r2 = self.client.get(
            f"/api/v1/complaints/{self.complaint_other.pk}/",
            **auth(self.owner),
        )
        self.assertEqual(r1.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(r2.status_code, status.HTTP_403_FORBIDDEN)

    def test_04_owner_cannot_access_food_report_gps_or_investigation(self):
        r_report = self.client.get(
            f"/api/v1/reports/{self.report_verified.pk}/",
            **auth(self.owner),
        )
        r_inv = self.client.get(
            f"/api/v1/complaints/{self.complaint_verified.pk}/investigation/",
            **auth(self.owner),
        )
        self.assertEqual(r_report.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(r_inv.status_code, status.HTTP_403_FORBIDDEN)

    def test_05_owner_cannot_patch_complaint_status_or_priority(self):
        resp = self.client.patch(
            f"/api/v1/complaints/{self.complaint_verified.pk}/",
            {"status": Complaint.Status.RESOLVED},
            format="json",
            **auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_06_verified_owner_can_submit_response_and_corrective_action(self):
        resp = self.client.post(
            f"/api/v1/complaints/{self.complaint_verified.pk}/responses/",
            {
                "response_text": "We sincerely apologize and discarded the entire batch.",
                "corrective_action": "Replaced dairy supplier and sanitized cold storage at 3C.",
            },
            format="json",
            **auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        self.assertEqual(data["complaint"], self.complaint_verified.pk)
        self.assertEqual(
            data["corrective_action"],
            "Replaced dairy supplier and sanitized cold storage at 3C.",
        )
        self.assertEqual(ComplaintResponse.objects.filter(complaint=self.complaint_verified).count(), 1)
        self.assertTrue(
            ReviewerActivity.objects.filter(
                complaint=self.complaint_verified,
                action_type=ReviewerActivity.ActionType.RESTAURANT_RESPONSE_ADDED,
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.customer,
                event_type=Notification.EventType.RESTAURANT_RESPONDED,
                related_complaint=self.complaint_verified,
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.reviewer,
                event_type=Notification.EventType.RESTAURANT_RESPONDED,
                related_complaint=self.complaint_verified,
            ).exists()
        )

        # Customer can view the response history on complaint detail without email leak
        cust_resp = self.client.get(
            f"/api/v1/complaints/{self.complaint_verified.pk}/",
            **auth(self.customer),
        )
        self.assertEqual(cust_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cust_resp.json()["responses"]), 1)
        self.assertNotIn(self.owner.email, str(cust_resp.json()["responses"]))

    def test_07_response_permissions_and_terminal_status_guards(self):
        # Other owner blocked
        r_other = self.client.post(
            f"/api/v1/complaints/{self.complaint_verified.pk}/responses/",
            {"response_text": "Hijack attempt"},
            format="json",
            **auth(self.other_owner),
        )
        self.assertEqual(r_other.status_code, status.HTTP_403_FORBIDDEN)

        # Unverified owner blocked
        r_unverified = self.client.post(
            f"/api/v1/complaints/{self.complaint_unverified.pk}/responses/",
            {"response_text": "Unverified response"},
            format="json",
            **auth(self.owner),
        )
        self.assertEqual(r_unverified.status_code, status.HTTP_403_FORBIDDEN)

        # Customer and reviewer cannot submit restaurant response
        r_cust = self.client.post(
            f"/api/v1/complaints/{self.complaint_verified.pk}/responses/",
            {"response_text": "Customer pretend"},
            format="json",
            **auth(self.customer),
        )
        self.assertEqual(r_cust.status_code, status.HTTP_403_FORBIDDEN)

        # Blank response rejected
        r_blank = self.client.post(
            f"/api/v1/complaints/{self.complaint_verified.pk}/responses/",
            {"response_text": "   "},
            format="json",
            **auth(self.owner),
        )
        self.assertEqual(r_blank.status_code, status.HTTP_400_BAD_REQUEST)

        # Closed complaint rejected
        self.complaint_verified.status = Complaint.Status.CLOSED
        self.complaint_verified.save(update_fields=["status"])
        r_closed = self.client.post(
            f"/api/v1/complaints/{self.complaint_verified.pk}/responses/",
            {"response_text": "Too late"},
            format="json",
            **auth(self.owner),
        )
        self.assertEqual(r_closed.status_code, status.HTTP_400_BAD_REQUEST)

    def test_08_restaurant_owner_can_list_and_read_own_notifications_only(self):
        n_own = Notification.objects.create(
            recipient=self.owner,
            event_type=Notification.EventType.COMPLAINT_SUBMITTED,
            message="New complaint for Verified Bistro",
            related_complaint=self.complaint_verified,
        )
        n_other = Notification.objects.create(
            recipient=self.other_owner,
            event_type=Notification.EventType.COMPLAINT_SUBMITTED,
            message="Secret for Other Palace",
        )
        resp = self.client.get("/api/v1/notifications/", **auth(self.owner))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in resp.json()]
        self.assertEqual(ids, [n_own.pk])
        self.assertNotIn(n_other.pk, ids)

        r_mark_other = self.client.patch(
            f"/api/v1/notifications/{n_other.pk}/",
            {"is_read": True},
            format="json",
            **auth(self.owner),
        )
        self.assertEqual(r_mark_other.status_code, status.HTTP_403_FORBIDDEN)

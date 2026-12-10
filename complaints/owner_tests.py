"""
Restaurant Owner complaint endpoint tests.
Tests for /api/v1/restaurant-complaints/ and response functionality.
"""
import io
from PIL import Image as PilImage
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from complaints.models import Complaint, ComplaintResponse
from food_reports.models import FoodReport
from restaurants.models import Restaurant
from users.models import User

BASE = "/api/v1/restaurant-complaints/"


def _auth(user) -> dict:
    return {"HTTP_AUTHORIZATION": f"Bearer {str(RefreshToken.for_user(user).access_token)}"}


def _make_user(role=User.Role.CUSTOMER, suffix="") -> User:
    return User.objects.create_user(
        email=f"user_{role}_{suffix}@test.com",
        password="Pass99!!",
        first_name="Test",
        last_name="User",
        role=role,
    )


def _make_png() -> SimpleUploadedFile:
    buf = io.BytesIO()
    PilImage.new("RGB", (10, 10), (200, 100, 50)).save(buf, format="PNG")
    return SimpleUploadedFile("img.png", buf.getvalue(), content_type="image/png")


def _make_restaurant(owner=None) -> Restaurant:
    r = Restaurant.objects.create(
        name="Test Dhaba",
        address="1 Main St",
        city="Hyderabad",
        state="Telangana",
        pincode="500001",
        is_active=True,
        is_verified=True,
    )
    if owner:
        r.owner = owner
        r.save()
    return r


def _make_submitted_report(customer, restaurant) -> FoodReport:
    report = FoodReport.objects.create(
        customer=customer,
        restaurant=restaurant,
        title="Hair in food",
        description="Found a hair",
        status=FoodReport.Status.SUBMITTED,
    )
    report.image.save("img.png", _make_png(), save=True)
    return report


def _make_complaint(customer, restaurant) -> Complaint:
    report = _make_submitted_report(customer, restaurant)
    return Complaint.objects.create(
        food_report=report,
        customer=customer,
        restaurant=restaurant,
        title="Complaint",
        description="Complaint description",
        category=Complaint.Category.HYGIENE,
        status=Complaint.Status.SUBMITTED,
    )


# ── List endpoint tests ───────────────────────────────────────────────────────

class TestOwnerComplaintList(APITestCase):

    def setUp(self):
        self.owner = _make_user(User.Role.RESTAURANT_USER, "owner1")
        self.other_owner = _make_user(User.Role.RESTAURANT_USER, "owner2")
        self.customer = _make_user(User.Role.CUSTOMER, "cust1")
        self.reviewer = _make_user(User.Role.REVIEWER, "rev1")

        self.restaurant = _make_restaurant(owner=self.owner)
        self.other_restaurant = _make_restaurant(owner=self.other_owner)

        self.complaint = _make_complaint(self.customer, self.restaurant)
        self.other_complaint = _make_complaint(self.customer, self.other_restaurant)

    def test_01_owner_sees_own_restaurant_complaints(self):
        resp = self.client.get(BASE, **_auth(self.owner))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [c["id"] for c in resp.json()]
        self.assertIn(self.complaint.pk, ids)

    def test_02_owner_does_not_see_other_restaurant_complaints(self):
        resp = self.client.get(BASE, **_auth(self.owner))
        ids = [c["id"] for c in resp.json()]
        self.assertNotIn(self.other_complaint.pk, ids)

    def test_03_customer_cannot_access_owner_endpoint(self):
        resp = self.client.get(BASE, **_auth(self.customer))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_04_reviewer_cannot_access_owner_endpoint(self):
        resp = self.client.get(BASE, **_auth(self.reviewer))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_05_unauthenticated_cannot_access(self):
        resp = self.client.get(BASE)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_06_status_filter_works(self):
        # Change to UNDER_REVIEW
        self.complaint.status = Complaint.Status.UNDER_REVIEW
        self.complaint.save()
        resp = self.client.get(f"{BASE}?status=UNDER_REVIEW", **_auth(self.owner))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        for c in resp.json():
            self.assertEqual(c["status"], "UNDER_REVIEW")

    def test_07_search_filter_works(self):
        resp = self.client.get(f"{BASE}?search=Hair", **_auth(self.owner))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [c["id"] for c in resp.json()]
        self.assertIn(self.complaint.pk, ids)

    def test_08_response_does_not_expose_customer_email(self):
        resp = self.client.get(BASE, **_auth(self.owner))
        data = resp.json()
        self.assertTrue(len(data) > 0)
        for c in data:
            self.assertNotIn("email", c)
            self.assertNotIn("customer", c)
            self.assertIn("customer_first_name", c)

    def test_09_response_does_not_expose_resolution_notes(self):
        resp = self.client.get(BASE, **_auth(self.owner))
        for c in resp.json():
            self.assertNotIn("resolution_notes", c)


# ── Detail endpoint tests ─────────────────────────────────────────────────────

class TestOwnerComplaintDetail(APITestCase):

    def setUp(self):
        self.owner = _make_user(User.Role.RESTAURANT_USER, "detail_owner")
        self.other_owner = _make_user(User.Role.RESTAURANT_USER, "detail_other")
        self.customer = _make_user(User.Role.CUSTOMER, "detail_cust")

        self.restaurant = _make_restaurant(owner=self.owner)
        self.other_restaurant = _make_restaurant(owner=self.other_owner)

        self.complaint = _make_complaint(self.customer, self.restaurant)
        self.other_complaint = _make_complaint(self.customer, self.other_restaurant)

    def test_10_owner_can_retrieve_own_complaint(self):
        resp = self.client.get(f"{BASE}{self.complaint.pk}/", **_auth(self.owner))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["id"], self.complaint.pk)

    def test_11_owner_cannot_retrieve_other_restaurant_complaint(self):
        resp = self.client.get(f"{BASE}{self.other_complaint.pk}/", **_auth(self.owner))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_12_detail_includes_food_report_image_field(self):
        resp = self.client.get(f"{BASE}{self.complaint.pk}/", **_auth(self.owner))
        data = resp.json()
        self.assertIn("food_report", data)
        self.assertIn("image", data["food_report"])

    def test_13_detail_includes_owner_response_as_none(self):
        resp = self.client.get(f"{BASE}{self.complaint.pk}/", **_auth(self.owner))
        self.assertIsNone(resp.json()["owner_response"])


# ── Response endpoint tests ───────────────────────────────────────────────────

class TestOwnerComplaintResponse(APITestCase):

    def setUp(self):
        self.owner = _make_user(User.Role.RESTAURANT_USER, "resp_owner")
        self.other_owner = _make_user(User.Role.RESTAURANT_USER, "resp_other")
        self.customer = _make_user(User.Role.CUSTOMER, "resp_cust")

        self.restaurant = _make_restaurant(owner=self.owner)
        self.other_restaurant = _make_restaurant(owner=self.other_owner)

        self.complaint = _make_complaint(self.customer, self.restaurant)
        self.other_complaint = _make_complaint(self.customer, self.other_restaurant)

    def test_14_owner_can_submit_response(self):
        resp = self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Thank you for letting us know. We are investigating."},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("response_text", resp.json())

    def test_15_owner_cannot_submit_duplicate_response(self):
        self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "First response."},
            format="json",
            **_auth(self.owner),
        )
        resp = self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Second attempt."},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_16_owner_can_update_response(self):
        self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Initial response."},
            format="json",
            **_auth(self.owner),
        )
        resp = self.client.patch(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Updated response."},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["response_text"], "Updated response.")

    def test_17_owner_cannot_respond_to_other_restaurant_complaint(self):
        resp = self.client.post(
            f"{BASE}{self.other_complaint.pk}/respond/",
            {"response_text": "Unauthorized response."},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_18_blank_response_rejected(self):
        resp = self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "   "},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_19_cannot_respond_to_closed_complaint(self):
        self.complaint.status = Complaint.Status.CLOSED
        self.complaint.save()
        resp = self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Late response."},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_20_response_appears_in_detail(self):
        self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "We take this seriously."},
            format="json",
            **_auth(self.owner),
        )
        resp = self.client.get(f"{BASE}{self.complaint.pk}/", **_auth(self.owner))
        self.assertIsNotNone(resp.json()["owner_response"])
        self.assertEqual(
            resp.json()["owner_response"]["response_text"],
            "We take this seriously.",
        )

    def test_21_customer_cannot_post_to_respond_endpoint(self):
        resp = self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Customer sneaking in."},
            format="json",
            **_auth(self.customer),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_22_unowned_restaurant_complaint_returns_403(self):
        """Restaurant with no owner returns 403 — not 404 — when queried."""
        orphan_restaurant = _make_restaurant(owner=None)
        orphan_complaint = _make_complaint(self.customer, orphan_restaurant)
        resp = self.client.get(
            f"{BASE}{orphan_complaint.pk}/",
            **_auth(self.owner),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_23_cannot_patch_response_on_closed_complaint(self):
        create_resp = self.client.post(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Initial response before closure."},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)

        self.complaint.status = Complaint.Status.CLOSED
        self.complaint.save(update_fields=["status"])

        patch_resp = self.client.patch(
            f"{BASE}{self.complaint.pk}/respond/",
            {"response_text": "Attempted post-closure edit."},
            format="json",
            **_auth(self.owner),
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_400_BAD_REQUEST)

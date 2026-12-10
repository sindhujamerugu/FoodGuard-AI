"""
Serializers for the Restaurant Owner complaint visibility endpoints.

Design principles:
- Never expose customer email, phone, or any PII beyond first name + last initial.
- Never expose resolution_notes (reviewer's internal field).
- ComplaintResponse: owner can submit/update their own response text only.
"""
from rest_framework import serializers
from complaints.models import Complaint, ComplaintResponse
from food_reports.models import FoodReport
from restaurants.models import Restaurant


# ── Minimal nested shapes ──────────────────────────────────────────────────────

class FoodReportForOwnerSerializer(serializers.ModelSerializer):
    """
    Minimal FoodReport fields an owner may see.
    image is included so the owner can view submitted evidence.
    location is excluded (customer GPS data).
    customer identity is excluded.
    """

    image = serializers.SerializerMethodField()

    class Meta:
        model = FoodReport
        fields = ["id", "title", "status", "created_at", "image"]
        read_only_fields = fields

    def get_image(self, obj: FoodReport) -> str | None:
        request = self.context.get("request")
        if obj.image and request:
            return request.build_absolute_uri(obj.image.url)
        return None


class RestaurantMinimalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Restaurant
        fields = ["id", "name", "city", "state"]
        read_only_fields = fields


# ── ComplaintResponse serializers ─────────────────────────────────────────────

class ComplaintResponseReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComplaintResponse
        fields = ["id", "response_text", "submitted_at", "updated_at"]
        read_only_fields = fields


class ComplaintResponseWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComplaintResponse
        fields = ["response_text"]

    def validate_response_text(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Response text cannot be blank.")
        if len(value) > 2000:
            raise serializers.ValidationError(
                "Response text must not exceed 2 000 characters."
            )
        return value


# ── Main owner-facing complaint serializer ────────────────────────────────────

class ComplaintForOwnerSerializer(serializers.ModelSerializer):
    """
    Read-only view of a Complaint for the verified restaurant owner.

    Intentionally omits:
      - customer PII (email, phone) — only first_name shown
      - resolution_notes (reviewer's internal field)
      - priority (operational detail not relevant to owner)
    """

    food_report  = FoodReportForOwnerSerializer(read_only=True)
    restaurant   = RestaurantMinimalSerializer(read_only=True)
    owner_response = serializers.SerializerMethodField()
    # Safe: only first name, no email/phone
    customer_first_name = serializers.SerializerMethodField()

    class Meta:
        model = Complaint
        fields = [
            "id",
            "food_report",
            "restaurant",
            "customer_first_name",
            "title",
            "description",
            "category",
            "status",
            "submitted_at",
            "updated_at",
            "resolved_at",
            "owner_response",
        ]
        read_only_fields = fields

    def get_customer_first_name(self, obj: Complaint) -> str:
        """Return only the customer's first name — no email or other PII."""
        if obj.customer:
            return obj.customer.first_name or "Customer"
        return "Customer"

    def get_owner_response(self, obj: Complaint) -> dict | None:
        request = self.context.get("request")
        if request is None:
            return None
        response = obj.owner_responses.filter(owner=request.user).first()
        if response is None:
            return None
        return ComplaintResponseReadSerializer(response).data

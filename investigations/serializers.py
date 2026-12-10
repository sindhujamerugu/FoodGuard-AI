from rest_framework import serializers

from complaints.models import Complaint
from investigations.models import InvestigationReview


class InvestigationReviewCreateSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=InvestigationReview.Decision.choices)
    remarks = serializers.CharField(allow_blank=False, trim_whitespace=True)
    complaint_id = serializers.IntegerField(required=False, allow_null=True)

    def validate_remarks(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Reviewer remarks must not be blank.")
        return value.strip()

    def validate_complaint_id(self, value: int | None) -> int | None:
        if value is not None and not Complaint.objects.filter(pk=value).exists():
            raise serializers.ValidationError("Complaint not found.")
        return value


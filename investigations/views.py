from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from complaints.models import Complaint
from food_reports.models import FoodReport
from investigations.permissions import IsReviewerOrAdmin
from investigations.serializers import InvestigationReviewCreateSerializer
from investigations.services import InvestigationError, InvestigationService


class InvestigationByReportView(APIView):
    """GET /api/v1/investigations/reports/<report_id>/"""

    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: dict, 403: dict, 404: dict})
    def get(self, request: Request, report_id: int) -> Response:
        data = InvestigationService().get_by_report_id(report_id, request=request)
        if data is None:
            return Response({"detail": "Investigation report not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(data, status=status.HTTP_200_OK)


class InvestigationByComplaintView(APIView):
    """GET /api/v1/investigations/complaints/<complaint_id>/"""

    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: dict, 403: dict, 404: dict})
    def get(self, request: Request, complaint_id: int) -> Response:
        data = InvestigationService().get_by_complaint_id(complaint_id, request=request)
        if data is None:
            return Response({"detail": "Investigation complaint not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(data, status=status.HTTP_200_OK)


class InvestigationReviewCreateView(APIView):
    """POST /api/v1/investigations/reports/<report_id>/reviews/"""

    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(request=InvestigationReviewCreateSerializer, responses={201: dict, 400: dict, 403: dict, 404: dict})
    def post(self, request: Request, report_id: int) -> Response:
        report = FoodReport.objects.filter(pk=report_id).first()
        if report is None:
            return Response({"detail": "Food report not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = InvestigationReviewCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        complaint = None
        complaint_id = serializer.validated_data.get("complaint_id")
        if complaint_id is not None:
            complaint = Complaint.objects.filter(pk=complaint_id).first()

        try:
            review = InvestigationService().record_review(
                food_report=report,
                reviewer=request.user,
                decision=serializer.validated_data["decision"],
                remarks=serializer.validated_data["remarks"],
                complaint=complaint,
            )
        except InvestigationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "id": review.pk,
                "food_report_id": review.food_report_id,
                "complaint_id": review.complaint_id,
                "decision": review.decision,
                "decision_label": review.get_decision_display(),
                "remarks": review.remarks,
                "reviewer": {
                    "id": request.user.pk,
                    "full_name": request.user.full_name or request.user.email,
                    "role": request.user.role,
                },
                "created_at": review.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


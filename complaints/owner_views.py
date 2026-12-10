"""
Restaurant Owner complaint views.
Mounted at /api/v1/restaurant-complaints/

Security model:
  - All views require RESTAURANT_USER role.
  - Queryset always filtered: complaint.restaurant__owner == request.user
  - No RESTAURANT_USER can ever see another owner's data.
  - resolution_notes (reviewer field) never exposed.
  - Customer PII (email/phone) never exposed.
"""
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from complaints.models import Complaint, ComplaintResponse
from complaints.owner_permissions import IsRestaurantOwnerRole, OwnsRestaurantForComplaint
from complaints.owner_serializers import (
    ComplaintForOwnerSerializer,
    ComplaintResponseReadSerializer,
    ComplaintResponseWriteSerializer,
)


def _owner_queryset(user):
    """Return complaints belonging to restaurants owned by user."""
    return (
        Complaint.objects.select_related(
            "customer", "restaurant", "food_report", "restaurant__owner"
        )
        .prefetch_related("owner_responses")
        .filter(restaurant__owner=user)
    )


class OwnerComplaintListView(APIView):
    """
    GET /api/v1/restaurant-complaints/
    List all complaints against the authenticated owner's restaurants.
    Optional query params: ?status=SUBMITTED&search=<text>
    """

    permission_classes = [IsRestaurantOwnerRole]

    def get(self, request: Request) -> Response:
        qs = _owner_queryset(request.user)

        # Status filter
        status_param = request.query_params.get("status", "").strip().upper()
        valid_statuses = [s[0] for s in Complaint.Status.choices]
        if status_param and status_param in valid_statuses:
            qs = qs.filter(status=status_param)

        # Text search across title and description
        search = request.query_params.get("search", "").strip()
        if search:
            from django.db.models import Q
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(category__icontains=search)
                | Q(food_report__title__icontains=search)
            )

        serializer = ComplaintForOwnerSerializer(
            qs, many=True, context={"request": request}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class OwnerComplaintDetailView(APIView):
    """
    GET /api/v1/restaurant-complaints/<pk>/
    Retrieve a single complaint.  Returns 403 if the complaint belongs to
    a different owner's restaurant.
    """

    permission_classes = [OwnsRestaurantForComplaint]

    def _get_object(self, pk: int):
        try:
            return (
                Complaint.objects.select_related(
                    "customer", "restaurant", "food_report", "restaurant__owner"
                )
                .prefetch_related("owner_responses")
                .get(pk=pk)
            )
        except Complaint.DoesNotExist:
            return None

    def get(self, request: Request, pk: int) -> Response:
        complaint = self._get_object(pk)
        if complaint is None:
            return Response(
                {"detail": "Complaint not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        self.check_object_permissions(request, complaint)
        return Response(
            ComplaintForOwnerSerializer(complaint, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class OwnerComplaintResponseView(APIView):
    """
    GET  /api/v1/restaurant-complaints/<pk>/respond/
    POST /api/v1/restaurant-complaints/<pk>/respond/
    PATCH /api/v1/restaurant-complaints/<pk>/respond/

    GET   — returns the owner's existing response or 404.
    POST  — submit a new response (one per owner per complaint).
    PATCH — update an existing response.

    Owners cannot change complaint status, priority, or resolution_notes.
    """

    permission_classes = [IsRestaurantOwnerRole, OwnsRestaurantForComplaint]

    def _get_complaint(self, pk: int):
        try:
            return (
                Complaint.objects.select_related(
                    "restaurant", "restaurant__owner"
                )
                .get(pk=pk)
            )
        except Complaint.DoesNotExist:
            return None

    def _get_response(self, complaint, owner):
        return ComplaintResponse.objects.filter(
            complaint=complaint, owner=owner
        ).first()

    def get(self, request: Request, pk: int) -> Response:
        complaint = self._get_complaint(pk)
        if complaint is None:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)
        self.check_object_permissions(request, complaint)

        resp = self._get_response(complaint, request.user)
        if resp is None:
            return Response(
                {"detail": "No response submitted yet."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            ComplaintResponseReadSerializer(resp).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request: Request, pk: int) -> Response:
        complaint = self._get_complaint(pk)
        if complaint is None:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)
        self.check_object_permissions(request, complaint)

        # Cannot respond to closed complaints
        if complaint.status == Complaint.Status.CLOSED:
            return Response(
                {"detail": "Cannot submit a response to a closed complaint."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if self._get_response(complaint, request.user):
            return Response(
                {"detail": "You have already submitted a response. Use PATCH to update it."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ComplaintResponseWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                response_obj = ComplaintResponse.objects.create(
                    complaint=complaint,
                    owner=request.user,
                    response_text=serializer.validated_data["response_text"],
                )
                from investigations.models import InvestigationAuditEvent
                from investigations.services import InvestigationAuditService
                InvestigationAuditService.record_event(
                    event_type=InvestigationAuditEvent.EventType.RESTAURANT_RESPONSE_SUBMITTED,
                    summary="Restaurant owner submitted a response.",
                    food_report=complaint.food_report,
                    complaint=complaint,
                    actor=request.user,
                    metadata={
                        "response_id": response_obj.pk,
                        "dedup_key": f"response_submitted:{response_obj.pk}",
                    },
                )
        except IntegrityError:
            return Response(
                {"detail": "A response already exists. Use PATCH to update it."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            ComplaintResponseReadSerializer(response_obj).data,
            status=status.HTTP_201_CREATED,
        )

    def patch(self, request: Request, pk: int) -> Response:
        complaint = self._get_complaint(pk)
        if complaint is None:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)
        self.check_object_permissions(request, complaint)

        if complaint.status == Complaint.Status.CLOSED:
            return Response(
                {"detail": "Cannot update a response on a closed complaint."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        resp = self._get_response(complaint, request.user)
        if resp is None:
            return Response(
                {"detail": "No response found. Use POST to submit your first response."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ComplaintResponseWriteSerializer(resp, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            serializer.save()
            from investigations.models import InvestigationAuditEvent
            from investigations.services import InvestigationAuditService
            InvestigationAuditService.record_event(
                event_type=InvestigationAuditEvent.EventType.RESTAURANT_RESPONSE_UPDATED,
                summary="Restaurant owner updated their response.",
                food_report=complaint.food_report,
                complaint=complaint,
                actor=request.user,
                metadata={
                    "response_id": resp.pk,
                },
            )
        return Response(
            ComplaintResponseReadSerializer(resp).data,
            status=status.HTTP_200_OK,
        )

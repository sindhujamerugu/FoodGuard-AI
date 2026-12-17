from rest_framework.permissions import BasePermission, SAFE_METHODS

from users.models import User


class IsComplaintOwner(BasePermission):
    """
    Object-level permission for Complaint instances.

    - CUSTOMER: own complaint only (read-only after creation).
    - REVIEWER: read + update (status / priority / resolution_notes).
    - ADMIN: full access.
    - RESTAURANT_USER: read-only access ONLY when they own the linked restaurant
      AND that restaurant is verified (`is_verified=True`). Unverified or other
      owners are explicitly denied.
    """

    message = "You do not have permission to access this complaint."

    def has_permission(self, request, view) -> bool:
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False

        role = request.user.role

        if role == User.Role.ADMIN:
            return True

        if role == User.Role.REVIEWER:
            # Reviewer gets read + update; DELETE is not exposed.
            return True

        if role == User.Role.CUSTOMER:
            return obj.customer_id == request.user.pk

        if role == User.Role.RESTAURANT_USER:
            return (
                request.method in SAFE_METHODS
                and obj.restaurant.owner_id == request.user.pk
                and bool(obj.restaurant.is_verified)
            )

        # Any other role: explicitly denied
        return False


class CanReviewComplaint(BasePermission):
    """
    View-level permission for PATCH (reviewer/admin workflow actions).

    Customers reach the view but are blocked from changing workflow
    fields inside ComplaintUpdateSerializer / the view guard.
    """

    message = "Only reviewers or admins may update complaint workflow fields."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.role in (
            User.Role.REVIEWER,
            User.Role.ADMIN,
        )


class ComplaintListCreatePermission(BasePermission):
    """
    GET  /api/v1/complaints/ — any authenticated user (filtered by role in view).
    POST /api/v1/complaints/ — CUSTOMER only.
    """

    message = "Only customers may create complaints."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.role == User.Role.CUSTOMER


class CanRespondToComplaint(BasePermission):
    """
    Permissions for GET/POST /api/v1/complaints/<id>/responses/.

    - GET: ADMIN, REVIEWER, CUSTOMER (own complaint), or verified RESTAURANT_USER owner.
    - POST: RESTAURANT_USER ONLY, owning a verified restaurant linked to the complaint.
    """

    message = "Only the verified owner of the associated restaurant may submit a complaint response."

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.role == User.Role.RESTAURANT_USER

    def has_object_permission(self, request, view, obj) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False

        role = request.user.role
        if request.method in SAFE_METHODS:
            if role in (User.Role.ADMIN, User.Role.REVIEWER):
                return True
            if role == User.Role.CUSTOMER:
                return obj.customer_id == request.user.pk
            if role == User.Role.RESTAURANT_USER:
                return obj.restaurant.owner_id == request.user.pk and bool(obj.restaurant.is_verified)
            return False

        return (
            role == User.Role.RESTAURANT_USER
            and obj.restaurant.owner_id == request.user.pk
            and bool(obj.restaurant.is_verified)
        )

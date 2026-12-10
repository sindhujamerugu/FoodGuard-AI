"""
Restaurant Owner complaint permissions.
Kept separate from complaints/permissions.py so existing
customer/reviewer/admin permission classes are never touched.
"""
from rest_framework.permissions import BasePermission, SAFE_METHODS
from users.models import User


class IsRestaurantOwnerRole(BasePermission):
    """View-level: authenticated RESTAURANT_USER only."""

    message = "Only restaurant owners may access this endpoint."

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.RESTAURANT_USER
        )


class OwnsRestaurantForComplaint(BasePermission):
    """
    Object-level: the authenticated user must be the verified owner of
    the restaurant associated with the complaint.

    - Works for Complaint objects: complaint.restaurant.owner == request.user
    - Works for ComplaintResponse objects: response.complaint.restaurant.owner == request.user
    """

    message = "You are not the verified owner of the restaurant for this complaint."

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role != User.Role.RESTAURANT_USER:
            return False

        # Support both Complaint objects and ComplaintResponse objects
        from complaints.models import Complaint, ComplaintResponse
        if isinstance(obj, ComplaintResponse):
            complaint = obj.complaint
        elif isinstance(obj, Complaint):
            complaint = obj
        else:
            return False

        return (
            complaint.restaurant.owner_id is not None
            and complaint.restaurant.owner_id == request.user.pk
        )

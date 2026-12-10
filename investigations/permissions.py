from rest_framework.permissions import BasePermission

from users.models import User


class IsReviewerOrAdmin(BasePermission):
    """Only authenticated REVIEWER and ADMIN roles may access investigations."""

    message = "Only Reviewer and Admin users may access investigation workspaces."

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.REVIEWER, User.Role.ADMIN)
        )


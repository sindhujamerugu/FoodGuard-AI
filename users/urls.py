from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from users.views import LoginView, LogoutView, ProfileView, RegisterView, StaffUsersListView

app_name = "users"

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("staff/", StaffUsersListView.as_view(), name="staff-list"),
    path("logout/", LogoutView.as_view(), name="logout"),
]

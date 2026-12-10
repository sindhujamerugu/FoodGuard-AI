from django.urls import path
from complaints.owner_views import (
    OwnerComplaintListView,
    OwnerComplaintDetailView,
    OwnerComplaintResponseView,
)

app_name = "owner_complaints"

urlpatterns = [
    path("", OwnerComplaintListView.as_view(), name="list"),
    path("<int:pk>/", OwnerComplaintDetailView.as_view(), name="detail"),
    path("<int:pk>/respond/", OwnerComplaintResponseView.as_view(), name="respond"),
]

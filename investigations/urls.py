from django.urls import path

from investigations.views import (
    InvestigationByComplaintView,
    InvestigationByReportView,
    InvestigationReviewCreateView,
)

app_name = "investigations"

urlpatterns = [
    path(
        "reports/<int:report_id>/",
        InvestigationByReportView.as_view(),
        name="investigation-by-report",
    ),
    path(
        "complaints/<int:complaint_id>/",
        InvestigationByComplaintView.as_view(),
        name="investigation-by-complaint",
    ),
    path(
        "reports/<int:report_id>/reviews/",
        InvestigationReviewCreateView.as_view(),
        name="investigation-review-create",
    ),
]


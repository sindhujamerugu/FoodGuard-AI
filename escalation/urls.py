from django.urls import path

from escalation.views import (
    EscalationDetailView,
    EscalationListCreateView,
    EscalationRunSlaCheckView,
)

app_name = "escalation"

urlpatterns = [
    path("", EscalationListCreateView.as_view(), name="list-create"),
    path("run-sla-check/", EscalationRunSlaCheckView.as_view(), name="run-sla-check"),
    path("<int:pk>/", EscalationDetailView.as_view(), name="detail"),
]

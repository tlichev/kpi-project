from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    DeviceViewSet,
    InterfaceViewSet,
    AlertViewSet,
    GeneratedReportViewSet,
    ReportScheduleViewSet,
    KPIThresholdViewSet,
    top_talkers,
    fleet_summary,
)
from apps.alerts.views import alertmanager_webhook

router = DefaultRouter()
router.register("devices", DeviceViewSet)
router.register("interfaces", InterfaceViewSet)
router.register("alerts", AlertViewSet)
router.register("reports", GeneratedReportViewSet)
router.register("schedules", ReportScheduleViewSet)
router.register("thresholds", KPIThresholdViewSet)

urlpatterns = [
    path("", include(router.urls)),
    path("metrics/top-talkers/", top_talkers, name="api-top-talkers"),
    path("metrics/summary/", fleet_summary, name="api-fleet-summary"),
    path("alerts/webhook/", alertmanager_webhook, name="alertmanager-webhook"),
]

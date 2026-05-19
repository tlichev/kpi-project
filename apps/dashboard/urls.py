from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.fleet_overview, name="fleet_overview"),
    path("devices/", views.device_list, name="device_list"),
    path("devices/add/", views.device_add, name="device_add"),
    path("devices/<int:pk>/", views.device_detail, name="device_detail"),
    path("reports/", views.reports_list, name="reports"),
    path("reports/schedule/", views.report_schedule_list, name="reports_schedule"),
    path("reports/schedule/create/", views.report_schedule_create, name="reports_schedule_create"),
    path("alerts/", views.alerts_list, name="alerts"),
    path("alerts/<int:pk>/resolve/", views.alert_resolve, name="alert_resolve"),
    path("settings/", views.settings_view, name="settings"),
]

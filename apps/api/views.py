from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.devices.models import Device, Interface, KPIThreshold
from apps.alerts.models import Alert
from apps.reports.models import GeneratedReport, ReportSchedule
from apps.metrics.promql import PrometheusQueryClient

from .serializers import (
    DeviceListSerializer,
    DeviceDetailSerializer,
    InterfaceSerializer,
    KPIThresholdSerializer,
    AlertSerializer,
    GeneratedReportSerializer,
    ReportScheduleSerializer,
)


class DeviceViewSet(viewsets.ModelViewSet):
    queryset = Device.objects.select_related("snmp_credential").prefetch_related(
        "interfaces", "thresholds"
    )

    def get_serializer_class(self):
        if self.action == "list":
            return DeviceListSerializer
        return DeviceDetailSerializer

    @action(detail=True, methods=["get"])
    def kpis(self, request, pk=None):
        """Return current KPI values from Prometheus for a device."""
        device = self.get_object()
        prom = PrometheusQueryClient()
        data = {
            "uptime_seconds": prom.get_device_uptime(device.name),
            "fleet_summary": prom.get_fleet_summary(),
            "interfaces": [],
        }
        for iface in device.interfaces.filter(is_monitored=True):
            bw = prom.get_interface_bandwidth(device.name, iface.if_name)
            err = prom.get_error_rate(device.name, iface.if_name)
            data["interfaces"].append(
                {"name": iface.if_name, **bw, **err}
            )
        return Response(data)

    @action(detail=True, methods=["get"])
    def interfaces(self, request, pk=None):
        """Return interface list with live oper-status from Prometheus."""
        device = self.get_object()
        prom = PrometheusQueryClient()
        status_data = prom.query(
            f'network_interface_oper_status{{device="{device.name}"}}'
        )
        status_map = {r["metric"]["interface"]: int(r["value"][1]) for r in status_data}

        ifaces = device.interfaces.all()
        serialized = InterfaceSerializer(ifaces, many=True).data
        for iface in serialized:
            iface["oper_status"] = status_map.get(iface["if_name"], -1)
        return Response(serialized)

    @action(detail=True, methods=["post"])
    def discover(self, request, pk=None):
        """Trigger interface discovery task for the device."""
        device = self.get_object()
        from apps.collector.tasks import discover_interfaces
        discover_interfaces.delay(device.id)
        return Response({"status": "discovery task dispatched"})

    @action(detail=True, methods=["post"])
    def poll(self, request, pk=None):
        """Trigger an immediate SNMP poll for the device."""
        device = self.get_object()
        from apps.collector.tasks import poll_device
        poll_device.delay(device.id)
        return Response({"status": "poll task dispatched"})


class InterfaceViewSet(viewsets.ModelViewSet):
    queryset = Interface.objects.select_related("device")
    serializer_class = InterfaceSerializer
    filterset_fields = ["device", "is_monitored"]


class AlertViewSet(viewsets.ModelViewSet):
    queryset = Alert.objects.select_related("device").order_by("-fired_at")
    serializer_class = AlertSerializer
    filterset_fields = ["device", "severity", "is_active"]

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        from django.utils import timezone
        alert = self.get_object()
        alert.is_active = False
        alert.resolved_at = timezone.now()
        alert.save(update_fields=["is_active", "resolved_at"])
        return Response({"status": "resolved"})


class GeneratedReportViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = GeneratedReport.objects.select_related("schedule").order_by("-generated_at")
    serializer_class = GeneratedReportSerializer


class ReportScheduleViewSet(viewsets.ModelViewSet):
    queryset = ReportSchedule.objects.select_related("template").prefetch_related("devices")
    serializer_class = ReportScheduleSerializer


class KPIThresholdViewSet(viewsets.ModelViewSet):
    queryset = KPIThreshold.objects.select_related("device")
    serializer_class = KPIThresholdSerializer


# -----------------------------------------------------------------------
# Fleet-level metric endpoints
# -----------------------------------------------------------------------

from rest_framework.decorators import api_view
from rest_framework.response import Response as DRFResponse


@api_view(["GET"])
def top_talkers(request):
    """Return top-10 interfaces by average inbound bandwidth."""
    prom = PrometheusQueryClient()
    n = int(request.query_params.get("n", 10))
    duration = request.query_params.get("duration", "1h")
    data = prom.get_top_talkers(n=n, duration=duration)
    return DRFResponse(data)


@api_view(["GET"])
def fleet_summary(request):
    """Return fleet-wide summary statistics."""
    prom = PrometheusQueryClient()
    total = Device.objects.filter(is_active=True).count()
    active_alerts = Alert.objects.filter(is_active=True).count()
    summary = prom.get_fleet_summary()
    summary["total_active_devices"] = total
    summary["active_alerts"] = active_alerts
    return DRFResponse(summary)

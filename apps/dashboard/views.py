from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages

from apps.devices.models import Device, SNMPCredential
from apps.alerts.models import Alert, NotificationChannel
from apps.reports.models import GeneratedReport, ReportSchedule, ReportTemplate


@login_required
def fleet_overview(request):
    devices = Device.objects.prefetch_related("alerts").order_by("name")
    active_alerts = Alert.objects.filter(is_active=True).select_related("device").order_by("-fired_at")[:10]
    context = {
        "devices": devices,
        "active_alerts": active_alerts,
        "total_devices": devices.count(),
        "active_devices": devices.filter(is_active=True).count(),
        "alert_count": Alert.objects.filter(is_active=True).count(),
    }
    return render(request, "dashboard/fleet_overview.html", context)


@login_required
def device_list(request):
    devices = Device.objects.prefetch_related("alerts").order_by("name")
    return render(request, "dashboard/device_list.html", {"devices": devices})


@login_required
def device_detail(request, pk):
    device = get_object_or_404(
        Device.objects.select_related("snmp_credential").prefetch_related(
            "interfaces", "thresholds", "alerts"
        ),
        pk=pk,
    )
    recent_alerts = device.alerts.order_by("-fired_at")[:20]
    return render(
        request,
        "dashboard/device_detail.html",
        {"device": device, "recent_alerts": recent_alerts},
    )


@login_required
def device_add(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        hostname = request.POST.get("hostname", "").strip()
        ip_address = request.POST.get("ip_address", "").strip()
        device_type = request.POST.get("device_type", "router")
        location = request.POST.get("location", "").strip()
        snmp_version = request.POST.get("snmp_version", "2c")
        community = request.POST.get("community", "public").strip()

        device = Device.objects.create(
            name=name,
            hostname=hostname,
            ip_address=ip_address,
            device_type=device_type,
            location=location,
        )
        SNMPCredential.objects.create(
            device=device,
            version=snmp_version,
            community=community,
        )
        from apps.collector.tasks import discover_interfaces
        discover_interfaces.delay(device.id)

        messages.success(request, f"Device '{name}' added. Interface discovery dispatched.")
        return redirect("dashboard:device_detail", pk=device.pk)

    return render(request, "dashboard/device_add.html")


@login_required
def reports_list(request):
    reports = GeneratedReport.objects.select_related("schedule").order_by("-generated_at")[:50]
    return render(request, "dashboard/reports_list.html", {"reports": reports})


@login_required
def report_schedule_list(request):
    schedules = ReportSchedule.objects.select_related("template").prefetch_related("devices")
    return render(request, "dashboard/report_schedule_list.html", {"schedules": schedules})


@login_required
def report_schedule_create(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        template_id = request.POST.get("template_id")
        frequency = request.POST.get("frequency", "daily")
        device_ids = request.POST.getlist("devices")
        recipients = [r.strip() for r in request.POST.get("recipients", "").split(",") if r.strip()]

        schedule = ReportSchedule.objects.create(
            name=name,
            template_id=template_id,
            frequency=frequency,
            recipients=recipients,
        )
        schedule.devices.set(device_ids)
        messages.success(request, f"Report schedule '{name}' created.")
        return redirect("dashboard:reports_schedule")

    templates = ReportTemplate.objects.all()
    devices = Device.objects.filter(is_active=True).order_by("name")
    return render(
        request,
        "dashboard/report_schedule_form.html",
        {"templates": templates, "devices": devices},
    )


@login_required
def alerts_list(request):
    alerts = Alert.objects.filter(is_active=True).select_related("device").order_by("-fired_at")
    return render(request, "dashboard/alerts_list.html", {"alerts": alerts})


@login_required
def alert_resolve(request, pk):
    from django.utils import timezone
    alert = get_object_or_404(Alert, pk=pk)
    alert.is_active = False
    alert.resolved_at = timezone.now()
    alert.save(update_fields=["is_active", "resolved_at"])
    messages.success(request, "Alert resolved.")
    return redirect("dashboard:alerts")


@login_required
def settings_view(request):
    channels = NotificationChannel.objects.all()
    return render(
        request,
        "dashboard/settings.html",
        {
            "channels": channels,
            "prometheus_url": __import__("django.conf", fromlist=["settings"]).settings.PROMETHEUS_URL,
        },
    )

import json
import logging

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Alert, AlertSeverity

logger = logging.getLogger("apps.alerts.views")


@csrf_exempt
@require_POST
def alertmanager_webhook(request):
    """
    Receives Alertmanager webhook payloads and creates/resolves Alert records.

    POST /api/alerts/webhook/
    """
    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    alerts_data = payload.get("alerts", [])
    processed = 0

    for alert_data in alerts_data:
        labels = alert_data.get("labels", {})
        annotations = alert_data.get("annotations", {})
        status = alert_data.get("status", "firing")
        device_name = labels.get("device", "unknown")
        severity = labels.get("severity", "warning")
        metric_name = labels.get("alertname", "unknown")

        from apps.devices.models import Device

        try:
            device = Device.objects.get(name=device_name)
        except Device.DoesNotExist:
            logger.warning("alertmanager_webhook: unknown device %s", device_name)
            continue

        if status == "firing":
            alert, created = Alert.objects.get_or_create(
                device=device,
                metric=metric_name,
                is_active=True,
                defaults={
                    "severity": severity,
                    "message": annotations.get("description", annotations.get("summary", "")),
                },
            )
            if created:
                from .tasks import send_alert_notifications
                send_alert_notifications.delay(alert.id)

        elif status == "resolved":
            Alert.objects.filter(
                device=device, metric=metric_name, is_active=True
            ).update(is_active=False, resolved_at=timezone.now())

        processed += 1

    return JsonResponse({"processed": processed})

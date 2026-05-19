import logging

import requests
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger("apps.alerts.tasks")


@shared_task
def send_alert_notifications(alert_id: int):
    """Send notifications for an Alert via all active channels."""
    from .models import Alert, NotificationChannel

    try:
        alert = Alert.objects.select_related("device").get(id=alert_id)
    except Alert.DoesNotExist:
        return

    channels = NotificationChannel.objects.filter(is_active=True)
    for channel in channels:
        try:
            if channel.channel_type == "email":
                _send_email(alert, channel)
            elif channel.channel_type == "slack":
                _send_slack(alert, channel)
            elif channel.channel_type == "webhook":
                _send_webhook(alert, channel)
        except Exception as exc:
            logger.error("Notification failed (channel %s): %s", channel.name, exc)

    alert.notified = True
    alert.save(update_fields=["notified"])


def _send_email(alert, channel):
    recipient = channel.config.get("to")
    if not recipient:
        return
    send_mail(
        subject=f"[{alert.severity.upper()}] {alert.device.name} — {alert.metric}",
        message=alert.message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[recipient],
    )


def _send_slack(alert, channel):
    webhook_url = channel.config.get("webhook_url")
    if not webhook_url:
        return
    payload = {
        "text": f":rotating_light: *[{alert.severity.upper()}]* {alert.message}",
        "attachments": [
            {
                "color": "danger" if alert.severity == "critical" else "warning",
                "fields": [
                    {"title": "Device", "value": alert.device.name, "short": True},
                    {"title": "Metric", "value": alert.metric, "short": True},
                ],
            }
        ],
    }
    requests.post(webhook_url, json=payload, timeout=5)


def _send_webhook(alert, channel):
    webhook_url = channel.config.get("webhook_url")
    if not webhook_url:
        return
    payload = {
        "alert_id": alert.id,
        "device": alert.device.name,
        "severity": alert.severity,
        "metric": alert.metric,
        "message": alert.message,
        "value": alert.value,
        "threshold": alert.threshold,
        "fired_at": alert.fired_at.isoformat(),
    }
    requests.post(webhook_url, json=payload, timeout=5)

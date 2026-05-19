"""Alert creation helpers called from the collector task."""
import logging

logger = logging.getLogger("apps.alerts.engine")


def check_interface_alerts(device, if_name: str, oper_status: int):
    """Create or reuse an active Alert when an interface goes down."""
    from .models import Alert, AlertSeverity

    existing = Alert.objects.filter(
        device=device,
        metric="ifOperStatus",
        message__contains=if_name,
        is_active=True,
    ).first()

    if oper_status == 2 and not existing:
        alert = Alert.objects.create(
            device=device,
            severity=AlertSeverity.CRITICAL,
            metric="ifOperStatus",
            message=f"Interface {if_name} on {device.name} is DOWN",
            value=float(oper_status),
        )
        logger.warning("Alert created: %s", alert)
        send_alert_notifications.delay(alert.id)

    elif oper_status == 1 and existing:
        from django.utils import timezone
        existing.is_active = False
        existing.resolved_at = timezone.now()
        existing.save(update_fields=["is_active", "resolved_at"])
        logger.info("Alert resolved: %s", existing)


def check_threshold_alerts(device, metric_name: str, value: float):
    """Evaluate KPIThreshold rules for a device metric."""
    from .models import Alert, AlertSeverity
    from apps.devices.models import KPIThreshold

    try:
        threshold = KPIThreshold.objects.get(device=device, metric_name=metric_name)
    except KPIThreshold.DoesNotExist:
        return

    def _breached(val, limit, comparison):
        if comparison == "gt":
            return val > limit
        return val < limit

    existing = Alert.objects.filter(
        device=device, metric=metric_name, is_active=True
    ).first()

    if _breached(value, threshold.critical_value, threshold.comparison):
        severity = AlertSeverity.CRITICAL
    elif _breached(value, threshold.warning_value, threshold.comparison):
        severity = AlertSeverity.WARNING
    else:
        if existing:
            from django.utils import timezone
            existing.is_active = False
            existing.resolved_at = timezone.now()
            existing.save(update_fields=["is_active", "resolved_at"])
        return

    if not existing:
        alert = Alert.objects.create(
            device=device,
            severity=severity,
            metric=metric_name,
            message=f"{metric_name} is {value:.2f} (threshold: {threshold.critical_value})",
            value=value,
            threshold=threshold.critical_value,
        )
        send_alert_notifications.delay(alert.id)


# avoid circular import — import task lazily
def _get_task():
    from apps.alerts.tasks import send_alert_notifications
    return send_alert_notifications


class _LazyTask:
    def delay(self, *args, **kwargs):
        _get_task().delay(*args, **kwargs)


send_alert_notifications = _LazyTask()

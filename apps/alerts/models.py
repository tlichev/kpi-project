from django.db import models


class AlertSeverity(models.TextChoices):
    WARNING = "warning", "Warning"
    CRITICAL = "critical", "Critical"
    INFO = "info", "Info"


class Alert(models.Model):
    device = models.ForeignKey(
        "devices.Device", on_delete=models.CASCADE, related_name="alerts"
    )
    severity = models.CharField(max_length=10, choices=AlertSeverity.choices)
    metric = models.CharField(max_length=100)
    message = models.TextField()
    value = models.FloatField(null=True, blank=True)
    threshold = models.FloatField(null=True, blank=True)
    fired_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notified = models.BooleanField(default=False)

    class Meta:
        ordering = ["-fired_at"]

    def __str__(self):
        return f"[{self.severity}] {self.device.name} — {self.metric}"


class NotificationChannel(models.Model):
    CHANNEL_TYPES = [
        ("email", "Email"),
        ("slack", "Slack"),
        ("webhook", "Webhook"),
    ]
    name = models.CharField(max_length=255)
    channel_type = models.CharField(max_length=20, choices=CHANNEL_TYPES)
    config = models.JSONField()  # {"to": "...", "webhook_url": "..."}
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.channel_type})"

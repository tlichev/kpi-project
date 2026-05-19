from django.db import models


class ReportTemplate(models.Model):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    template = models.CharField(max_length=255)  # path to Django template

    def __str__(self):
        return self.name


class ReportSchedule(models.Model):
    FREQUENCY = [
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
    ]
    name = models.CharField(max_length=255)
    template = models.ForeignKey(ReportTemplate, on_delete=models.PROTECT)
    devices = models.ManyToManyField("devices.Device")
    frequency = models.CharField(max_length=10, choices=FREQUENCY)
    recipients = models.JSONField(default=list)  # list of email strings
    is_active = models.BooleanField(default=True)
    last_sent = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.frequency})"


class GeneratedReport(models.Model):
    schedule = models.ForeignKey(
        ReportSchedule, on_delete=models.CASCADE, related_name="reports"
    )
    generated_at = models.DateTimeField(auto_now_add=True)
    file_path = models.CharField(max_length=500)
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self):
        return f"Report {self.schedule.name} @ {self.generated_at:%Y-%m-%d %H:%M}"

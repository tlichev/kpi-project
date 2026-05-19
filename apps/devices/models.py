from django.db import models
from django.utils import timezone


class DeviceType(models.TextChoices):
    ROUTER = "router", "Router"
    SWITCH = "switch", "Switch"
    FIREWALL = "firewall", "Firewall"
    ACCESS_POINT = "ap", "Access Point"


class SNMPVersion(models.TextChoices):
    V2C = "2c", "v2c"
    V3 = "v3", "v3"


class Device(models.Model):
    name = models.CharField(max_length=255, unique=True)
    hostname = models.CharField(max_length=255)
    ip_address = models.GenericIPAddressField()
    device_type = models.CharField(max_length=20, choices=DeviceType.choices)
    location = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    last_polled = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.ip_address})"

    def mark_polled(self):
        self.last_polled = timezone.now()
        self.save(update_fields=["last_polled"])


class SNMPCredential(models.Model):
    device = models.OneToOneField(
        Device, on_delete=models.CASCADE, related_name="snmp_credential"
    )
    version = models.CharField(
        max_length=3, choices=SNMPVersion.choices, default=SNMPVersion.V2C
    )
    community = models.CharField(max_length=255, blank=True)  # v2c
    # SNMPv3 fields
    username = models.CharField(max_length=255, blank=True)
    auth_protocol = models.CharField(max_length=10, blank=True)  # MD5, SHA
    auth_passphrase = models.CharField(max_length=255, blank=True)
    priv_protocol = models.CharField(max_length=10, blank=True)  # DES, AES
    priv_passphrase = models.CharField(max_length=255, blank=True)
    port = models.PositiveIntegerField(default=161)

    def __str__(self):
        return f"SNMP {self.version} credential for {self.device.name}"


class Interface(models.Model):
    device = models.ForeignKey(
        Device, on_delete=models.CASCADE, related_name="interfaces"
    )
    if_index = models.PositiveIntegerField()
    if_name = models.CharField(max_length=255)
    if_alias = models.CharField(max_length=255, blank=True)
    if_speed = models.BigIntegerField(default=0)  # bits/s
    is_monitored = models.BooleanField(default=True)

    class Meta:
        unique_together = ("device", "if_index")
        ordering = ["if_index"]

    def __str__(self):
        return f"{self.device.name} — {self.if_name}"


class KPIThreshold(models.Model):
    device = models.ForeignKey(
        Device, on_delete=models.CASCADE, related_name="thresholds"
    )
    metric_name = models.CharField(max_length=100)
    warning_value = models.FloatField()
    critical_value = models.FloatField()
    comparison = models.CharField(
        max_length=10,
        choices=[("gt", "Greater than"), ("lt", "Less than")],
        default="gt",
    )

    class Meta:
        unique_together = ("device", "metric_name")

    def __str__(self):
        return f"{self.device.name} — {self.metric_name}"

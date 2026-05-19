from rest_framework import serializers
from apps.devices.models import Device, SNMPCredential, Interface, KPIThreshold
from apps.alerts.models import Alert, NotificationChannel
from apps.reports.models import GeneratedReport, ReportSchedule, ReportTemplate


class SNMPCredentialSerializer(serializers.ModelSerializer):
    class Meta:
        model = SNMPCredential
        exclude = ("auth_passphrase", "priv_passphrase")  # never expose secrets via API


class InterfaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interface
        fields = "__all__"


class KPIThresholdSerializer(serializers.ModelSerializer):
    class Meta:
        model = KPIThreshold
        fields = "__all__"


class DeviceListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Device
        fields = (
            "id", "name", "hostname", "ip_address", "device_type",
            "location", "is_active", "last_polled",
        )


class DeviceDetailSerializer(serializers.ModelSerializer):
    snmp_credential = SNMPCredentialSerializer(read_only=True)
    interfaces = InterfaceSerializer(many=True, read_only=True)
    thresholds = KPIThresholdSerializer(many=True, read_only=True)

    class Meta:
        model = Device
        fields = "__all__"


class AlertSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = Alert
        fields = "__all__"


class NotificationChannelSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationChannel
        fields = "__all__"


class ReportTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReportTemplate
        fields = "__all__"


class ReportScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReportSchedule
        fields = "__all__"


class GeneratedReportSerializer(serializers.ModelSerializer):
    schedule_name = serializers.CharField(source="schedule.name", read_only=True)

    class Meta:
        model = GeneratedReport
        fields = "__all__"

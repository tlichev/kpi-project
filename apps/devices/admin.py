from django.contrib import admin
from .models import Device, SNMPCredential, Interface, KPIThreshold


class SNMPCredentialInline(admin.StackedInline):
    model = SNMPCredential
    extra = 0


class InterfaceInline(admin.TabularInline):
    model = Interface
    extra = 0
    readonly_fields = ("if_index",)


class KPIThresholdInline(admin.TabularInline):
    model = KPIThreshold
    extra = 0


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "ip_address", "device_type", "location", "is_active", "last_polled")
    list_filter = ("device_type", "is_active")
    search_fields = ("name", "hostname", "ip_address", "location")
    readonly_fields = ("created_at", "updated_at", "last_polled")
    inlines = [SNMPCredentialInline, InterfaceInline, KPIThresholdInline]


@admin.register(Interface)
class InterfaceAdmin(admin.ModelAdmin):
    list_display = ("device", "if_index", "if_name", "if_alias", "if_speed", "is_monitored")
    list_filter = ("device", "is_monitored")
    search_fields = ("if_name", "if_alias", "device__name")


@admin.register(KPIThreshold)
class KPIThresholdAdmin(admin.ModelAdmin):
    list_display = ("device", "metric_name", "warning_value", "critical_value", "comparison")
    list_filter = ("device", "comparison")

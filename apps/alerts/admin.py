from django.contrib import admin
from .models import Alert, NotificationChannel


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ("device", "severity", "metric", "is_active", "notified", "fired_at", "resolved_at")
    list_filter = ("severity", "is_active", "notified")
    search_fields = ("device__name", "metric", "message")
    readonly_fields = ("fired_at",)


@admin.register(NotificationChannel)
class NotificationChannelAdmin(admin.ModelAdmin):
    list_display = ("name", "channel_type", "is_active")
    list_filter = ("channel_type", "is_active")

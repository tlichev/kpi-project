from django.contrib import admin
from .models import ReportTemplate, ReportSchedule, GeneratedReport


@admin.register(ReportTemplate)
class ReportTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "template")


@admin.register(ReportSchedule)
class ReportScheduleAdmin(admin.ModelAdmin):
    list_display = ("name", "frequency", "is_active", "last_sent")
    list_filter = ("frequency", "is_active")
    filter_horizontal = ("devices",)


@admin.register(GeneratedReport)
class GeneratedReportAdmin(admin.ModelAdmin):
    list_display = ("schedule", "generated_at", "period_start", "period_end", "file_path")
    readonly_fields = ("generated_at",)

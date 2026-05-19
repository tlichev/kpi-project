"""PDF report generator using WeasyPrint."""
import base64
import io
import logging
import os
from datetime import datetime

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger("apps.reports.generator")


def _build_chart_png(labels: list, data_in: list, data_out: list, title: str) -> str:
    """Render a bandwidth chart with matplotlib and return as base64 PNG."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(labels, data_in, label="In (bps)", color="#3b82f6")
    ax.plot(labels, data_out, label="Out (bps)", color="#f97316")
    ax.set_title(title)
    ax.set_xlabel("Time")
    ax.set_ylabel("Bandwidth (bps)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def generate_pdf_report(
    schedule_id: int,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
) -> str | None:
    """
    Generate a PDF report for a ReportSchedule and return the saved file path.
    Creates a GeneratedReport record on success.
    """
    from apps.reports.models import ReportSchedule, GeneratedReport
    from apps.metrics.promql import PrometheusQueryClient

    try:
        schedule = ReportSchedule.objects.select_related("template").prefetch_related(
            "devices__interfaces"
        ).get(id=schedule_id)
    except ReportSchedule.DoesNotExist:
        logger.error("generate_pdf_report: schedule %s not found", schedule_id)
        return None

    now = timezone.now()
    if period_end is None:
        period_end = now
    if period_start is None:
        from datetime import timedelta
        delta_map = {"daily": 1, "weekly": 7, "monthly": 30}
        period_start = now - timedelta(days=delta_map.get(schedule.frequency, 1))

    prom = PrometheusQueryClient()

    # Build per-device data
    devices_data = []
    up_count = 0
    down_count = 0

    for device in schedule.devices.all():
        interfaces = []
        for iface in device.interfaces.filter(is_monitored=True):
            bw = prom.get_interface_bandwidth(device.name, iface.if_name)
            errors = prom.get_error_rate(device.name, iface.if_name)
            interfaces.append(
                {
                    "name": iface.if_name,
                    "alias": iface.if_alias,
                    "avg_bw_in": bw["in_bps"],
                    "avg_bw_out": bw["out_bps"],
                    "in_errors": errors["in_errors"],
                    "out_errors": errors["out_errors"],
                }
            )

        # Simple up/down count based on active alerts
        from apps.alerts.models import Alert
        is_down = Alert.objects.filter(
            device=device, metric="ifOperStatus", is_active=True
        ).exists()
        if is_down:
            down_count += 1
        else:
            up_count += 1

        devices_data.append({"device": device, "interfaces": interfaces})

    summary = prom.get_fleet_summary()
    summary["total_devices"] = schedule.devices.count()
    summary["up_count"] = up_count
    summary["down_count"] = down_count

    # Generate a bandwidth chart for the report cover
    chart_b64 = None
    if devices_data:
        first_device = devices_data[0]["device"]
        first_iface = devices_data[0]["interfaces"]
        if first_iface:
            chart_b64 = _build_chart_png(
                labels=["Period start", "Period end"],
                data_in=[first_iface[0]["avg_bw_in"], first_iface[0]["avg_bw_in"]],
                data_out=[first_iface[0]["avg_bw_out"], first_iface[0]["avg_bw_out"]],
                title=f"Bandwidth — {first_device.name}/{first_iface[0]['name']}",
            )

    context = {
        "schedule": schedule,
        "summary": summary,
        "devices": devices_data,
        "chart_b64": chart_b64,
        "period_start": period_start,
        "period_end": period_end,
        "generated_at": now,
    }

    template_name = schedule.template.template or "reports/default_report.html"
    html_content = render_to_string(template_name, context)

    # Save PDF
    from weasyprint import HTML

    output_dir = os.path.join(settings.MEDIA_ROOT, "reports", str(schedule_id))
    os.makedirs(output_dir, exist_ok=True)
    filename = f"{now.strftime('%Y%m%d_%H%M%S')}.pdf"
    file_path = os.path.join(output_dir, filename)

    HTML(string=html_content, base_url=settings.MEDIA_ROOT).write_pdf(file_path)

    GeneratedReport.objects.create(
        schedule=schedule,
        file_path=file_path,
        period_start=period_start,
        period_end=period_end,
    )

    schedule.last_sent = now
    schedule.save(update_fields=["last_sent"])

    logger.info("PDF report generated: %s", file_path)
    return file_path

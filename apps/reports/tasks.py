import logging

from celery import shared_task
from django.core.mail import EmailMessage
from django.conf import settings

logger = logging.getLogger("apps.reports.tasks")


@shared_task
def send_scheduled_reports(frequency: str):
    """Generate and email reports for all active schedules matching the given frequency."""
    from apps.reports.models import ReportSchedule
    from apps.reports.generator import generate_pdf_report

    schedules = ReportSchedule.objects.filter(frequency=frequency, is_active=True)
    for schedule in schedules:
        try:
            file_path = generate_pdf_report(schedule.id)
            if file_path:
                email_report.delay(schedule.id, file_path)
        except Exception as exc:
            logger.error("send_scheduled_reports: error for schedule %s: %s", schedule.id, exc)


@shared_task
def email_report(schedule_id: int, file_path: str):
    """Email a generated PDF report to all recipients of a schedule."""
    from apps.reports.models import ReportSchedule

    try:
        schedule = ReportSchedule.objects.get(id=schedule_id)
    except ReportSchedule.DoesNotExist:
        return

    if not schedule.recipients:
        logger.warning("email_report: schedule %s has no recipients", schedule_id)
        return

    subject = f"Network KPI Report — {schedule.name}"
    body = (
        f"Please find attached the {schedule.frequency} network KPI report for {schedule.name}.\n\n"
        "This report was generated automatically. Do not reply to this email."
    )

    email = EmailMessage(
        subject=subject,
        body=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=schedule.recipients,
    )

    with open(file_path, "rb") as f:
        email.attach(f"kpi_report_{schedule.name}.pdf", f.read(), "application/pdf")

    email.send()
    logger.info("Report emailed for schedule %s to %s", schedule_id, schedule.recipients)

import logging
import time

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger("apps.collector.tasks")

_COUNTER32_MAX = 2**32
_COUNTER64_MAX = 2**64


def _octets_to_bps(delta_octets: int, elapsed_seconds: float) -> float:
    if elapsed_seconds <= 0:
        return 0.0
    return (delta_octets * 8) / elapsed_seconds


def _delta_with_wraparound(current: int, previous: int, bits: int = 32) -> int:
    max_val = 2**bits
    if current >= previous:
        return current - previous
    return max_val - previous + current


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def poll_device(self, device_id: int):
    """Poll a single device via SNMP and update Prometheus metrics."""
    from apps.devices.models import Device
    from apps.collector.snmp import SNMPClient
    from apps.collector.oids import (
        COMMON_OIDS,
        INTERFACE_TABLE_OIDS,
        IF_HC_OIDS,
        CISCO_CPU_OID,
        CISCO_MEM_USED,
        CISCO_MEM_FREE,
    )
    from apps.metrics.prometheus_metrics import (
        IFACE_BW_IN,
        IFACE_BW_OUT,
        IFACE_UTIL_IN,
        IFACE_UTIL_OUT,
        IFACE_ERRORS,
        IFACE_STATUS,
        DEVICE_UPTIME,
        DEVICE_CPU,
        DEVICE_MEMORY_USED,
        POLL_DURATION,
        POLL_ERRORS,
    )
    from apps.alerts.engine import check_interface_alerts

    try:
        device = Device.objects.select_related("snmp_credential").get(
            id=device_id, is_active=True
        )
    except Device.DoesNotExist:
        logger.warning("poll_device: device %s not found or inactive", device_id)
        return

    if not hasattr(device, "snmp_credential"):
        logger.warning("poll_device: device %s has no SNMP credential", device.name)
        return

    poll_start = time.monotonic()

    try:
        client = SNMPClient(device, device.snmp_credential)

        # --- system scalars ---
        try:
            scalars = client.get(list(COMMON_OIDS.values()))
        except Exception as exc:
            POLL_ERRORS.labels(device=device.name, error_type="get_scalars").inc()
            logger.error("poll_device: scalar GET failed for %s: %s", device.name, exc)
            raise self.retry(exc=exc)

        uptime_raw = scalars.get(COMMON_OIDS["sysUpTime"], "0")
        try:
            uptime_seconds = int(uptime_raw) / 100.0
            DEVICE_UPTIME.labels(device=device.name).set(uptime_seconds)
        except (ValueError, TypeError):
            pass

        # --- interface table ---
        now = timezone.now()
        try:
            iface_data = client.get_interface_table(
                {**INTERFACE_TABLE_OIDS, **IF_HC_OIDS}
            )
        except Exception as exc:
            POLL_ERRORS.labels(device=device.name, error_type="walk_interfaces").inc()
            logger.error("poll_device: interface walk failed for %s: %s", device.name, exc)
            raise self.retry(exc=exc)

        for idx, values in iface_data.items():
            if_name = values.get("ifDescr", f"if{idx}")

            # oper status
            oper_status = int(values.get("ifOperStatus", 1))
            IFACE_STATUS.labels(device=device.name, interface=if_name).set(oper_status)

            # errors
            in_errors = int(values.get("ifInErrors", 0))
            out_errors = int(values.get("ifOutErrors", 0))
            IFACE_ERRORS.labels(device=device.name, interface=if_name, direction="in").set(in_errors)
            IFACE_ERRORS.labels(device=device.name, interface=if_name, direction="out").set(out_errors)

            # bandwidth — prefer HC 64-bit counters
            in_octets = int(values.get("ifHCInOctets", values.get("ifInOctets", 0)))
            out_octets = int(values.get("ifHCOutOctets", values.get("ifOutOctets", 0)))
            use_hc = "ifHCInOctets" in values
            bits = 64 if use_hc else 32

            # retrieve previous poll from cache
            from django.core.cache import cache

            cache_key_in = f"snmp:{device.id}:{idx}:in"
            cache_key_out = f"snmp:{device.id}:{idx}:out"
            cache_key_ts = f"snmp:{device.id}:{idx}:ts"

            prev_in = cache.get(cache_key_in)
            prev_out = cache.get(cache_key_out)
            prev_ts = cache.get(cache_key_ts)

            cache.set(cache_key_in, in_octets, timeout=300)
            cache.set(cache_key_out, out_octets, timeout=300)
            cache.set(cache_key_ts, now.timestamp(), timeout=300)

            if prev_in is not None and prev_ts is not None:
                elapsed = now.timestamp() - prev_ts
                if elapsed > 0:
                    delta_in = _delta_with_wraparound(in_octets, int(prev_in), bits)
                    delta_out = _delta_with_wraparound(out_octets, int(prev_out), bits)
                    bps_in = _octets_to_bps(delta_in, elapsed)
                    bps_out = _octets_to_bps(delta_out, elapsed)

                    IFACE_BW_IN.labels(device=device.name, interface=if_name).set(bps_in)
                    IFACE_BW_OUT.labels(device=device.name, interface=if_name).set(bps_out)

                    if_speed = int(values.get("ifSpeed", 0))
                    if if_speed > 0:
                        util_in = min((bps_in / if_speed) * 100, 100.0)
                        util_out = min((bps_out / if_speed) * 100, 100.0)
                        IFACE_UTIL_IN.labels(device=device.name, interface=if_name).set(util_in)
                        IFACE_UTIL_OUT.labels(device=device.name, interface=if_name).set(util_out)

            # fire alert if interface is down
            if oper_status == 2:
                check_interface_alerts(device, if_name, oper_status)

        # --- Cisco CPU / Memory ---
        device_type = device.device_type
        if device_type in ("router", "switch"):
            try:
                cpu_rows = client.walk(CISCO_CPU_OID)
                if cpu_rows:
                    cpu_val = float(cpu_rows[0]["value"])
                    DEVICE_CPU.labels(device=device.name).set(cpu_val)

                mem_used_rows = client.walk(CISCO_MEM_USED)
                mem_free_rows = client.walk(CISCO_MEM_FREE)
                if mem_used_rows:
                    used = int(mem_used_rows[0]["value"])
                    DEVICE_MEMORY_USED.labels(device=device.name).set(used)
            except Exception:
                pass  # not all routers/switches are Cisco

        device.mark_polled()

    except self.MaxRetriesExceededError:
        POLL_ERRORS.labels(device=device.name, error_type="max_retries").inc()
        logger.error("poll_device: max retries exceeded for device %s", device.name)
    finally:
        elapsed = time.monotonic() - poll_start
        POLL_DURATION.labels(device=device.name).observe(elapsed)


@shared_task
def poll_all_devices():
    """Dispatch poll_device for every active device. Called by Celery Beat every 60 s."""
    from apps.devices.models import Device

    device_ids = Device.objects.filter(is_active=True).values_list("id", flat=True)
    for device_id in device_ids:
        poll_device.delay(device_id)
    logger.info("poll_all_devices: dispatched %d device poll tasks", len(device_ids))


@shared_task
def discover_interfaces(device_id: int):
    """Walk ifDescr/ifAlias and create/update Interface records for a device."""
    from apps.devices.models import Device, Interface
    from apps.collector.snmp import SNMPClient
    from apps.collector.oids import INTERFACE_TABLE_OIDS, IF_HC_OIDS

    try:
        device = Device.objects.select_related("snmp_credential").get(id=device_id)
    except Device.DoesNotExist:
        logger.warning("discover_interfaces: device %s not found", device_id)
        return

    client = SNMPClient(device, device.snmp_credential)

    descr_rows = client.walk(INTERFACE_TABLE_OIDS["ifDescr"])
    alias_rows = client.walk(IF_HC_OIDS["ifAlias"])
    speed_rows = client.walk(INTERFACE_TABLE_OIDS["ifSpeed"])

    alias_map = {row["index"]: row["value"] for row in alias_rows}
    speed_map = {row["index"]: int(row["value"]) for row in speed_rows}

    for row in descr_rows:
        idx = int(row["index"])
        Interface.objects.update_or_create(
            device=device,
            if_index=idx,
            defaults={
                "if_name": row["value"],
                "if_alias": alias_map.get(str(idx), ""),
                "if_speed": speed_map.get(str(idx), 0),
            },
        )

    logger.info(
        "discover_interfaces: found %d interfaces on %s",
        len(descr_rows),
        device.name,
    )


@shared_task
def send_scheduled_report(report_config_id: int):
    """Generate PDF and email it for a given ReportSchedule."""
    from apps.reports.generator import generate_pdf_report
    from apps.reports.tasks import email_report

    file_path = generate_pdf_report(report_config_id)
    if file_path:
        email_report.delay(report_config_id, file_path)

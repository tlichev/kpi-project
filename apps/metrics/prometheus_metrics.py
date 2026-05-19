"""
Prometheus metric definitions.

Safe to import multiple times — checks REGISTRY before registering
to avoid duplicate-metric errors on Celery worker restarts.
"""
from prometheus_client import Gauge, Counter, Histogram, REGISTRY


def _get_or_create(metric_class, name, documentation, labelnames=(), **kwargs):
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]
    return metric_class(name, documentation, labelnames, **kwargs)


IFACE_BW_IN = _get_or_create(
    Gauge,
    "network_interface_bandwidth_in_bps",
    "Inbound bandwidth in bits per second",
    ["device", "interface"],
)

IFACE_BW_OUT = _get_or_create(
    Gauge,
    "network_interface_bandwidth_out_bps",
    "Outbound bandwidth in bits per second",
    ["device", "interface"],
)

IFACE_UTIL_IN = _get_or_create(
    Gauge,
    "network_interface_utilisation_in_percent",
    "Inbound utilisation 0-100",
    ["device", "interface"],
)

IFACE_UTIL_OUT = _get_or_create(
    Gauge,
    "network_interface_utilisation_out_percent",
    "Outbound utilisation 0-100",
    ["device", "interface"],
)

IFACE_ERRORS = _get_or_create(
    Gauge,
    "network_interface_errors_total",
    "Total interface errors",
    ["device", "interface", "direction"],
)

IFACE_STATUS = _get_or_create(
    Gauge,
    "network_interface_oper_status",
    "Interface oper status: 1=up 2=down",
    ["device", "interface"],
)

DEVICE_UPTIME = _get_or_create(
    Gauge,
    "network_device_uptime_seconds",
    "Device uptime in seconds",
    ["device"],
)

DEVICE_CPU = _get_or_create(
    Gauge,
    "network_device_cpu_percent",
    "Device CPU utilisation percent",
    ["device"],
)

DEVICE_MEMORY_USED = _get_or_create(
    Gauge,
    "network_device_memory_used_bytes",
    "Device memory used bytes",
    ["device"],
)

POLL_DURATION = _get_or_create(
    Histogram,
    "snmp_poll_duration_seconds",
    "SNMP poll duration",
    ["device"],
)

POLL_ERRORS = _get_or_create(
    Counter,
    "snmp_poll_errors_total",
    "Total SNMP poll errors",
    ["device", "error_type"],
)

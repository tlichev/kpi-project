import logging
from datetime import datetime
from typing import Any

import requests
from django.conf import settings

logger = logging.getLogger("apps.metrics.promql")


class PrometheusQueryClient:
    """Thin wrapper around the Prometheus HTTP API."""

    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or getattr(settings, "PROMETHEUS_URL", "http://prometheus:9090")).rstrip("/")

    def _get(self, path: str, params: dict) -> Any:
        url = f"{self.base_url}{path}"
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "success":
                logger.error("Prometheus query failed: %s", data)
                return []
            return data["data"]["result"]
        except requests.RequestException as exc:
            logger.error("Prometheus request error (%s): %s", url, exc)
            return []

    def query(self, promql_expr: str) -> list[dict]:
        """Instant query — returns current value(s)."""
        return self._get("/api/v1/query", {"query": promql_expr})

    def query_range(
        self,
        promql_expr: str,
        start: datetime,
        end: datetime,
        step: str = "60s",
    ) -> list[dict]:
        """Range query — returns time series over [start, end]."""
        return self._get(
            "/api/v1/query_range",
            {
                "query": promql_expr,
                "start": start.timestamp(),
                "end": end.timestamp(),
                "step": step,
            },
        )

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def get_interface_bandwidth(
        self, device: str, interface: str, duration: str = "1h"
    ) -> dict:
        bw_in = self.query(
            f'avg_over_time(network_interface_bandwidth_in_bps{{device="{device}",interface="{interface}"}}[{duration}])'
        )
        bw_out = self.query(
            f'avg_over_time(network_interface_bandwidth_out_bps{{device="{device}",interface="{interface}"}}[{duration}])'
        )
        return {
            "in_bps": float(bw_in[0]["value"][1]) if bw_in else 0.0,
            "out_bps": float(bw_out[0]["value"][1]) if bw_out else 0.0,
        }

    def get_device_uptime(self, device: str) -> float:
        result = self.query(f'network_device_uptime_seconds{{device="{device}"}}')
        if result:
            return float(result[0]["value"][1])
        return 0.0

    def get_top_talkers(self, n: int = 10, duration: str = "1h") -> list[dict]:
        """Return top-N interfaces by average inbound bandwidth."""
        results = self.query(
            f"topk({n}, avg_over_time(network_interface_bandwidth_in_bps[{duration}]))"
        )
        return [
            {
                "device": r["metric"].get("device"),
                "interface": r["metric"].get("interface"),
                "bps_in": float(r["value"][1]),
            }
            for r in results
        ]

    def get_error_rate(
        self, device: str, interface: str, duration: str = "1h"
    ) -> dict:
        in_errors = self.query(
            f'avg_over_time(network_interface_errors_total{{device="{device}",interface="{interface}",direction="in"}}[{duration}])'
        )
        out_errors = self.query(
            f'avg_over_time(network_interface_errors_total{{device="{device}",interface="{interface}",direction="out"}}[{duration}])'
        )
        return {
            "in_errors": float(in_errors[0]["value"][1]) if in_errors else 0.0,
            "out_errors": float(out_errors[0]["value"][1]) if out_errors else 0.0,
        }

    def get_fleet_summary(self) -> dict:
        up_result = self.query('count(network_interface_oper_status == 1)')
        down_result = self.query('count(network_interface_oper_status == 2)')
        cpu_result = self.query('avg(network_device_cpu_percent)')
        mem_result = self.query('sum(network_device_memory_used_bytes)')
        return {
            "interfaces_up": int(up_result[0]["value"][1]) if up_result else 0,
            "interfaces_down": int(down_result[0]["value"][1]) if down_result else 0,
            "avg_cpu_percent": float(cpu_result[0]["value"][1]) if cpu_result else 0.0,
            "total_memory_used_bytes": float(mem_result[0]["value"][1]) if mem_result else 0.0,
        }

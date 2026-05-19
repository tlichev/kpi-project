import logging
import time
from typing import Any

logger = logging.getLogger("apps.collector.snmp")

_COUNTER32_MAX = 2**32
_COUNTER64_MAX = 2**64
_MAX_RETRIES = 3
_RETRY_BACKOFF = 2  # seconds


def _delta_with_wraparound(current: int, previous: int, bits: int = 32) -> int:
    """Return counter delta, correcting for 32- or 64-bit wraparound."""
    max_val = 2**bits
    if current >= previous:
        return current - previous
    return max_val - previous + current


class SNMPClient:
    """Thin SNMP wrapper supporting v2c and v3 with automatic retries."""

    def __init__(self, device, credential):
        self.device = device
        self.credential = credential
        self._session = None

    # ------------------------------------------------------------------
    # Session management
    # ------------------------------------------------------------------

    def _build_v2c_session(self):
        from easysnmp import Session

        return Session(
            hostname=self.device.ip_address,
            community=self.credential.community,
            version=2,
            remote_port=self.credential.port,
            timeout=5,
            retries=1,
        )

    def _build_v3_session(self):
        from easysnmp import Session

        return Session(
            hostname=self.device.ip_address,
            version=3,
            remote_port=self.credential.port,
            security_username=self.credential.username,
            security_level=self._v3_security_level(),
            auth_protocol=self.credential.auth_protocol or "MD5",
            auth_password=self.credential.auth_passphrase,
            privacy_protocol=self.credential.priv_protocol or "AES",
            privacy_password=self.credential.priv_passphrase,
            timeout=5,
            retries=1,
        )

    def _v3_security_level(self) -> str:
        if self.credential.priv_passphrase:
            return "auth_with_privacy"
        if self.credential.auth_passphrase:
            return "auth_without_privacy"
        return "no_auth_or_privacy"

    def _get_session(self):
        if self._session is None:
            if self.credential.version == "v3":
                self._session = self._build_v3_session()
            else:
                self._session = self._build_v2c_session()
        return self._session

    # ------------------------------------------------------------------
    # Retry helper
    # ------------------------------------------------------------------

    def _with_retries(self, fn, *args, **kwargs):
        last_exc = None
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "SNMP error on %s (attempt %d/%d): %s",
                    self.device.name,
                    attempt,
                    _MAX_RETRIES,
                    exc,
                )
                self._session = None  # force session rebuild
                if attempt < _MAX_RETRIES:
                    time.sleep(_RETRY_BACKOFF)
        raise last_exc

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, oid_list: list[str]) -> dict[str, Any]:
        """Fetch a list of scalar OIDs. Returns {oid: value}."""

        def _do():
            session = self._get_session()
            items = session.get(oid_list)
            return {item.oid: item.value for item in items}

        return self._with_retries(_do)

    def walk(self, base_oid: str) -> list[dict]:
        """Walk an OID subtree. Returns list of {oid, value, index}."""

        def _do():
            session = self._get_session()
            items = session.walk(base_oid)
            return [
                {"oid": item.oid, "value": item.value, "index": item.oid_index}
                for item in items
            ]

        return self._with_retries(_do)

    def bulk_walk(self, base_oid: str, max_repetitions: int = 25) -> list[dict]:
        """Bulk-walk using GETBULK (v2c/v3 only)."""

        def _do():
            session = self._get_session()
            items = session.bulkwalk(base_oid, max_repetitions=max_repetitions)
            return [
                {"oid": item.oid, "value": item.value, "index": item.oid_index}
                for item in items
            ]

        return self._with_retries(_do)

    # ------------------------------------------------------------------
    # Convenience methods
    # ------------------------------------------------------------------

    def get_interface_table(self, oid_map: dict[str, str]) -> dict[str, dict]:
        """
        Walk multiple interface-table OIDs and pivot to
        {if_index: {metric_name: value}}.
        """
        result: dict[str, dict] = {}
        for name, base_oid in oid_map.items():
            rows = self.walk(base_oid)
            for row in rows:
                idx = row["index"]
                result.setdefault(idx, {})[name] = row["value"]
        return result

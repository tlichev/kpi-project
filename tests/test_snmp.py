"""Tests for SNMPClient — all SNMP I/O is mocked."""
from unittest.mock import MagicMock, patch
import pytest


def _make_snmp_item(oid, value, index="1"):
    item = MagicMock()
    item.oid = oid
    item.value = value
    item.oid_index = index
    return item


@pytest.fixture
def device():
    d = MagicMock()
    d.name = "test-router"
    d.ip_address = "192.168.1.1"
    d.device_type = "router"
    return d


@pytest.fixture
def credential_v2c():
    c = MagicMock()
    c.version = "2c"
    c.community = "public"
    c.port = 161
    return c


@pytest.fixture
def credential_v3():
    c = MagicMock()
    c.version = "v3"
    c.username = "snmpuser"
    c.auth_protocol = "SHA"
    c.auth_passphrase = "authpass"
    c.priv_protocol = "AES"
    c.priv_passphrase = "privpass"
    c.port = 161
    return c


class TestSNMPClientGet:
    @patch("apps.collector.snmp.easysnmp", create=True)
    def test_get_returns_oid_value_dict(self, mock_easysnmp, device, credential_v2c):
        from apps.collector.snmp import SNMPClient

        mock_session = MagicMock()
        mock_session.get.return_value = [
            _make_snmp_item("1.3.6.1.2.1.1.3.0", "12345"),
        ]
        with patch("apps.collector.snmp.SNMPClient._build_v2c_session", return_value=mock_session):
            client = SNMPClient(device, credential_v2c)
            result = client.get(["1.3.6.1.2.1.1.3.0"])

        assert "1.3.6.1.2.1.1.3.0" in result
        assert result["1.3.6.1.2.1.1.3.0"] == "12345"

    @patch("apps.collector.snmp.SNMPClient._build_v2c_session")
    def test_get_retries_on_failure(self, mock_build, device, credential_v2c):
        from apps.collector.snmp import SNMPClient
        import time

        mock_session = MagicMock()
        mock_session.get.side_effect = [Exception("timeout"), Exception("timeout"), MagicMock(return_value=[])]

        mock_build.return_value = mock_session

        client = SNMPClient(device, credential_v2c)
        with patch("apps.collector.snmp.time.sleep"):  # skip actual backoff
            with pytest.raises(Exception):
                client.get(["1.3.6.1.2.1.1.3.0"])

        assert mock_session.get.call_count == 3


class TestSNMPClientWalk:
    @patch("apps.collector.snmp.SNMPClient._build_v2c_session")
    def test_walk_returns_list(self, mock_build, device, credential_v2c):
        from apps.collector.snmp import SNMPClient

        mock_session = MagicMock()
        mock_session.walk.return_value = [
            _make_snmp_item("1.3.6.1.2.1.2.2.1.2.1", "GigabitEthernet0/0", "1"),
            _make_snmp_item("1.3.6.1.2.1.2.2.1.2.2", "GigabitEthernet0/1", "2"),
        ]
        mock_build.return_value = mock_session

        client = SNMPClient(device, credential_v2c)
        result = client.walk("1.3.6.1.2.1.2.2.1.2")

        assert len(result) == 2
        assert result[0]["value"] == "GigabitEthernet0/0"
        assert result[0]["index"] == "1"


class TestCounterWrap:
    def test_32bit_wraparound(self):
        from apps.collector.tasks import _delta_with_wraparound

        current = 100
        previous = 2**32 - 500
        delta = _delta_with_wraparound(current, previous, bits=32)
        assert delta == 600

    def test_no_wraparound(self):
        from apps.collector.tasks import _delta_with_wraparound

        delta = _delta_with_wraparound(1000, 200, bits=32)
        assert delta == 800

    def test_64bit_wraparound(self):
        from apps.collector.tasks import _delta_with_wraparound

        current = 50
        previous = 2**64 - 1000
        delta = _delta_with_wraparound(current, previous, bits=64)
        assert delta == 1050

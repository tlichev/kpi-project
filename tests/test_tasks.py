"""Tests for Celery tasks — SNMP calls are mocked."""
from unittest.mock import MagicMock, patch
from django.test import TestCase
from apps.devices.models import Device, SNMPCredential


class PollAllDevicesTest(TestCase):
    def test_dispatches_poll_per_active_device(self):
        Device.objects.create(
            name="r1", hostname="r1", ip_address="10.0.0.1", device_type="router", is_active=True
        )
        Device.objects.create(
            name="r2", hostname="r2", ip_address="10.0.0.2", device_type="router", is_active=True
        )
        Device.objects.create(
            name="r3-inactive", hostname="r3", ip_address="10.0.0.3", device_type="router", is_active=False
        )

        with patch("apps.collector.tasks.poll_device.delay") as mock_delay:
            from apps.collector.tasks import poll_all_devices
            poll_all_devices()
            assert mock_delay.call_count == 2


class DiscoverInterfacesTest(TestCase):
    def setUp(self):
        self.device = Device.objects.create(
            name="sw-test", hostname="sw", ip_address="10.0.0.5", device_type="switch"
        )
        SNMPCredential.objects.create(device=self.device, version="2c", community="public")

    def test_creates_interface_records(self):
        mock_client = MagicMock()
        mock_client.walk.side_effect = [
            # ifDescr rows
            [{"oid": "...", "value": "GigabitEthernet0/0", "index": "1"}],
            # ifAlias rows
            [{"oid": "...", "value": "Uplink to core", "index": "1"}],
            # ifSpeed rows
            [{"oid": "...", "value": "1000000000", "index": "1"}],
        ]

        with patch("apps.collector.tasks.SNMPClient", return_value=mock_client):
            from apps.collector.tasks import discover_interfaces
            discover_interfaces(self.device.id)

        from apps.devices.models import Interface
        iface = Interface.objects.get(device=self.device, if_index=1)
        assert iface.if_name == "GigabitEthernet0/0"
        assert iface.if_alias == "Uplink to core"
        assert iface.if_speed == 1_000_000_000

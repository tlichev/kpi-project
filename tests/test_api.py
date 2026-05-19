"""Tests for the REST API endpoints."""
import json
import pytest
from django.test import TestCase, Client
from django.contrib.auth.models import User
from apps.devices.models import Device, SNMPCredential


class DeviceAPITest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_superuser("admin", "admin@example.com", "password")
        self.client.login(username="admin", password="password")

        self.device = Device.objects.create(
            name="test-router",
            hostname="router.test",
            ip_address="10.0.0.1",
            device_type="router",
            is_active=True,
        )
        SNMPCredential.objects.create(
            device=self.device,
            version="2c",
            community="public",
        )

    def test_list_devices(self):
        resp = self.client.get("/api/devices/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("results", data)
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["name"], "test-router")

    def test_device_detail(self):
        resp = self.client.get(f"/api/devices/{self.device.pk}/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["name"], "test-router")
        self.assertIn("snmp_credential", data)

    def test_create_device(self):
        payload = {
            "name": "new-switch",
            "hostname": "switch.test",
            "ip_address": "10.0.0.2",
            "device_type": "switch",
            "is_active": True,
        }
        resp = self.client.post(
            "/api/devices/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(Device.objects.filter(name="new-switch").exists())

    def test_poll_action_dispatches_task(self):
        from unittest.mock import patch
        with patch("apps.collector.tasks.poll_device.delay") as mock_delay:
            resp = self.client.post(f"/api/devices/{self.device.pk}/poll/")
            self.assertEqual(resp.status_code, 200)
            mock_delay.assert_called_once_with(self.device.pk)

    def test_discover_action_dispatches_task(self):
        from unittest.mock import patch
        with patch("apps.collector.tasks.discover_interfaces.delay") as mock_delay:
            resp = self.client.post(f"/api/devices/{self.device.pk}/discover/")
            self.assertEqual(resp.status_code, 200)
            mock_delay.assert_called_once_with(self.device.pk)


class AlertAPITest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_superuser("admin2", "admin2@example.com", "password")
        self.client.login(username="admin2", password="password")

        self.device = Device.objects.create(
            name="fw-01",
            hostname="fw.test",
            ip_address="10.0.0.254",
            device_type="firewall",
        )

    def test_alertmanager_webhook_creates_alert(self):
        payload = {
            "alerts": [
                {
                    "labels": {"device": "fw-01", "severity": "critical", "alertname": "InterfaceDown"},
                    "annotations": {"description": "Interface eth0 is down"},
                    "status": "firing",
                }
            ]
        }
        resp = self.client.post(
            "/api/alerts/webhook/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        from apps.alerts.models import Alert
        self.assertTrue(Alert.objects.filter(device=self.device, is_active=True).exists())

    def test_alertmanager_webhook_resolves_alert(self):
        from apps.alerts.models import Alert
        alert = Alert.objects.create(
            device=self.device,
            severity="critical",
            metric="InterfaceDown",
            message="Interface eth0 is down",
            is_active=True,
        )
        payload = {
            "alerts": [
                {
                    "labels": {"device": "fw-01", "severity": "critical", "alertname": "InterfaceDown"},
                    "annotations": {},
                    "status": "resolved",
                }
            ]
        }
        self.client.post(
            "/api/alerts/webhook/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        alert.refresh_from_db()
        self.assertFalse(alert.is_active)
        self.assertIsNotNone(alert.resolved_at)

    def test_resolve_alert_action(self):
        from apps.alerts.models import Alert
        alert = Alert.objects.create(
            device=self.device,
            severity="warning",
            metric="HighCPU",
            message="CPU > 90%",
            is_active=True,
        )
        resp = self.client.post(f"/api/alerts/{alert.pk}/resolve/")
        self.assertEqual(resp.status_code, 200)
        alert.refresh_from_db()
        self.assertFalse(alert.is_active)


class FleetSummaryAPITest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_superuser("admin3", "admin3@example.com", "password")
        self.client.login(username="admin3", password="password")

    def test_fleet_summary_endpoint(self):
        from unittest.mock import patch
        with patch("apps.api.views.PrometheusQueryClient") as MockProm:
            MockProm.return_value.get_fleet_summary.return_value = {
                "interfaces_up": 10,
                "interfaces_down": 1,
                "avg_cpu_percent": 35.5,
                "total_memory_used_bytes": 512000000,
            }
            resp = self.client.get("/api/metrics/summary/")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertIn("total_active_devices", data)

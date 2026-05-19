"""Tests for the /metrics endpoint."""
from django.test import TestCase, Client, override_settings


class MetricsEndpointTest(TestCase):
    def setUp(self):
        self.client = Client()

    @override_settings(METRICS_TOKEN="")
    def test_metrics_accessible_without_token_when_not_configured(self):
        resp = self.client.get("/metrics")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"python_gc_objects_collected_total", resp.content)

    @override_settings(METRICS_TOKEN="secret-token")
    def test_metrics_requires_bearer_token(self):
        resp = self.client.get("/metrics")
        self.assertEqual(resp.status_code, 403)

    @override_settings(METRICS_TOKEN="secret-token")
    def test_metrics_accessible_with_correct_token(self):
        resp = self.client.get("/metrics", HTTP_AUTHORIZATION="Bearer secret-token")
        self.assertEqual(resp.status_code, 200)

    @override_settings(METRICS_TOKEN="secret-token")
    def test_metrics_rejected_with_wrong_token(self):
        resp = self.client.get("/metrics", HTTP_AUTHORIZATION="Bearer wrong-token")
        self.assertEqual(resp.status_code, 403)

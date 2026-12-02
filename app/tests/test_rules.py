import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class RulesTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"ALERT_THRESHOLD_C": "30"}))
        self.client = self.enterContext(TestClient(app))

    def test_index_identifies_rules_release(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["service"], "rules")
        self.assertTrue(response.json()["version"])
        self.assertGreaterEqual(response.json()["release"], 1)

    def test_threshold_is_inclusive(self):
        for temperature, expected in ((29.9, False), (30, True), (35, True)):
            with self.subTest(temperature=temperature):
                response = self.client.post(
                    "/alerts/evaluate",
                    json={"device_id": "kitchen-01", "temperature_c": temperature},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["alert"], expected)
                self.assertEqual(response.json()["threshold_c"], 30)

    def test_invalid_device_id_returns_422(self):
        response = self.client.post(
            "/alerts/evaluate", json={"device_id": "bad id", "temperature_c": 31}
        )
        self.assertEqual(response.status_code, 422)

    def test_health_checks(self):
        self.assertEqual(self.client.get("/health/live").json(), {"status": "alive"})
        self.assertEqual(self.client.get("/health/ready").status_code, 503)
        with patch.object(app.state, "ready_at", 0.0):
            self.assertEqual(self.client.get("/health/ready").json(), {"status": "ready"})

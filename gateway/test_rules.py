"""Checks the detection rules without a broker.  Run: python3 test_rules.py"""
import unittest

from live_dashboard import Monitor

from readings import problem


class Rules(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.m = Monitor(clock=lambda: self.now)

    def rules(self):
        return [a["rule"] for a in self.m.alerts]

    def send(self, n, gap, temp=26.0):
        for _ in range(n):
            self.m.telemetry("sensor01", {"temp": temp, "humidity": 60, "source": "esp32"})
            self.now += gap
            self.m.tick()

    def test_normal_is_quiet(self):
        self.send(60, 5)
        self.assertEqual(self.rules(), [])
        self.assertTrue(self.m.snapshot()["devices"]["sensor01"]["hardware"])

    def test_impossible_value_does_not_replace_reading(self):
        self.send(3, 5)
        self.send(3, 0.1, 99.9)
        self.assertEqual(self.rules(), ["impossible-value"])
        self.assertEqual(self.m.alerts[0]["count"], 3)
        self.assertEqual(self.m.snapshot()["devices"]["sensor01"]["temp"], 26.0)

    def test_second_sensor(self):
        def both(t, t2):
            self.m.telemetry("sensor01", {"temp": t, "humidity": 60, "temp2": t2, "humidity2": 55})
            self.now += 5
        both(26.0, 28.0)
        both(26.0, 40.0)          # one odd reading is not enough
        both(26.0, 27.0)
        self.assertEqual(self.rules(), [])
        both(35.0, 27.0)
        both(36.0, 27.0)
        self.assertEqual(self.rules(), ["sensor-mismatch"])
        self.assertEqual(self.m.snapshot()["devices"]["sensor01"]["temp2"], 27.0)
        self.now += 60
        self.assertIsNone(self.m.snapshot()["devices"]["sensor01"]["temp2"])

    def test_incomplete_readings(self):
        good = {"temp": 25, "humidity": 50, "ts": 1797934366}
        self.assertIsNone(problem(good))
        for change, why in (({"ts": None}, "no time"), ({"ts": 12}, "no time"), ({"humidity": None}, "no humidity"),
                            ({"humidity": 140}, "impossible humidity"), ({"temp": True}, "no temperature"),
                            ({"temp": 99.9}, "impossible temperature")):
            self.assertEqual(problem({**good, **change}), why)
        self.assertEqual(problem([1]), "not a reading")

    def test_bad_update(self):
        self.m.telemetry("sensor01", {"temp": 25, "humidity": 50, "fw": 2, "update": "refused: not signed by us"})
        self.assertEqual((self.rules(), self.m.blocked), (["bad-update"], 1))
        self.m.telemetry("sensor01", {"temp": 25, "humidity": 50, "fw": 3, "update": "installed version 3"})
        self.assertEqual((self.rules(), self.m.snapshot()["devices"]["sensor01"]["fw"]), (["bad-update"], 3))

    def test_platform(self):
        row = lambda **k: self.m.platform({"method": "POST", "uri": "/Mobius/sensor01/telemetry", "rsc": "", **k})
        row(cn="bridge", origin="Cbridge", status=201, rsc="2001")
        self.assertEqual((self.m.stored, self.rules()), (1, []))
        row(cn="dashboard", origin="Cbridge", status=403)
        row(cn="dashboard", origin="Cdashboard", status=403, rsc="4103")
        row(cn="", origin="Cdashboard", status=400)
        self.m.rules_changed({"nev": {"rep": {"m2m:acp": {"pv": {"acr": [{"acor": ["Cintruder"], "acop": 63}]}}}}})
        self.assertEqual(sorted(self.rules()), ["access-rules-changed", "fake-app-identity", "platform-denied",
                                                "platform-no-certificate"])
        self.assertIn("Cintruder", self.m.alerts[0]["detail"])

    def test_flood(self):
        self.send(5, 5)
        self.send(200, 0.05)
        self.assertEqual(self.rules(), ["message-flood"])

    def test_silence_then_back(self):
        self.send(1, 25)
        self.assertEqual(self.rules(), ["device-offline"])
        self.send(1, 1)
        self.assertTrue(self.m.devices["sensor01"]["online"])

    def test_topic_violation(self):
        self.m.security({"type": "mqtt_acl_deny", "id": "sensor01-esp32",
                         "raw": "Denied PUBLISH from sensor01-esp32 (d0, q1, r0, m9, 'campus/sensor02b/telemetry', ... (90 bytes))"})
        self.assertEqual(self.rules(), ["topic-violation"])
        self.assertIn("campus/sensor02b/telemetry", self.m.alerts[0]["detail"])

    def test_refused_clients(self):
        for raw in ("OpenSSL Error[0]: error:0A0000C7:SSL routines::peer did not return a certificate",
                    "Client <unknown> disconnected: protocol error."):
            self.m.security({"type": "mqtt_tls_fail", "raw": raw})
        self.assertEqual((self.rules(), self.m.blocked), (["no-certificate"], 1))
        self.now += 1
        self.m.security({"type": "mqtt_tls_fail", "raw": "OpenSSL Error[0]: error:0A000086:SSL routines::certificate verify failed"})
        self.assertIn("revoked-certificate", self.rules())


if __name__ == "__main__":
    unittest.main()

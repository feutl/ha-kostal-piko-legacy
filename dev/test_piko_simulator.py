"""Exercise the simulator through the installed, unmodified kostalpiko library."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from kostalpiko.kostalpiko import Piko
import requests

from piko_simulator import (
    BA_MEASUREMENTS,
    DEFAULT_DATA,
    MEASUREMENTS,
    load_data,
    make_server,
)


class PikoSimulatorTests(unittest.TestCase):
    """Verify real HTTP parsing, credentials, and live fixture edits."""

    def setUp(self) -> None:
        """Run a server with an independent editable fixture."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.fixture = Path(self.directory.name) / "data.json"
        self.fixture.write_bytes(DEFAULT_DATA.read_bytes())
        self.server = make_server("127.0.0.1", 0, self.fixture)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.piko = Piko(self.url, "pvserver", "simulator")

    def stop_server(self) -> None:
        """Stop the request loop and release its socket."""
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_identity(self) -> None:
        """Parse the synthetic device identity using the upstream XPath."""
        data = load_data(self.fixture)
        self.assertEqual(self.piko._get_info(), [data["serial"], data["model"]])

    def test_all_measurements(self) -> None:
        """Assert every sensor's exact parsed value and numeric type."""
        expected = load_data(self.fixture)
        self.piko.update()
        self.assertIsNotNone(self.piko.data)
        self.assertIsNotNone(self.piko.ba_data)
        for name in MEASUREMENTS:
            with self.subTest(sensor=name):
                actual = getattr(self.piko.data, f"get_{name}")()
                self.assertEqual(actual, expected[name])
                self.assertIsInstance(actual, (int, float))
        for name in BA_MEASUREMENTS:
            with self.subTest(sensor=name):
                self.assertEqual(
                    getattr(self.piko.ba_data, f"get_{name}")(), expected[name]
                )
        self.assertEqual(self.piko.data.get_piko_status(), expected["status"])

    def test_live_edits_and_night_readings(self) -> None:
        """Read fixture changes without restarting, including zero production."""
        self.piko.update()
        data = load_data(self.fixture)
        data.update(current_power=0, daily_energy=0.0, status="off")
        self.fixture.write_text(json.dumps(data), encoding="utf-8")
        self.piko.update()
        self.assertEqual(self.piko.data.get_current_power(), 0)
        self.assertEqual(self.piko.data.get_daily_energy(), 0.0)
        self.assertEqual(self.piko.data.get_piko_status(), "off")

    def test_authentication(self) -> None:
        """Reject missing and incorrect development credentials."""
        for auth in (None, ("pvserver", "incorrect")):
            with self.subTest(auth=auth):
                response = requests.get(
                    self.url + "/index.fhtml", auth=auth, timeout=5
                )
                self.assertEqual(response.status_code, 401)
                self.assertIn("Basic", response.headers["WWW-Authenticate"])

    def test_unknown_path(self) -> None:
        """Do not return success-shaped data for unsupported paths."""
        response = requests.get(
            self.url + "/missing", auth=("pvserver", "simulator"), timeout=5
        )
        self.assertEqual(response.status_code, 404)

    def test_invalid_fixture(self) -> None:
        """Log malformed input and return an explicit server error."""
        self.fixture.write_text("{", encoding="utf-8")
        with self.assertLogs("piko_simulator", level="ERROR"):
            response = requests.get(
                self.url + "/index.fhtml", auth=("pvserver", "simulator"), timeout=5
            )
        self.assertEqual(response.status_code, 500)

    def test_fixture_validation(self) -> None:
        """Reject missing fields, invalid types, and nonfinite numbers."""
        original = load_data(self.fixture)
        for key, value in (
            ("current_power", 1.5), ("current_power", True),
            ("l1_voltage", -1), ("daily_energy", float("nan")),
            ("serial", ""), ("status", None), ("string1_current", "3.1"),
        ):
            with self.subTest(field=key, value=value):
                self.fixture.write_text(
                    json.dumps({**original, key: value}), encoding="utf-8"
                )
                with self.assertRaises(ValueError):
                    load_data(self.fixture)


if __name__ == "__main__":
    unittest.main()

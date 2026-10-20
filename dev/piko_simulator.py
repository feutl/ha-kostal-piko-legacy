"""Serve synthetic legacy Piko HTML for the real kostalpiko HTTP parser."""

import argparse
import base64
from functools import partial
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import math
from pathlib import Path
import signal

LOGGER = logging.getLogger(__name__)
DEFAULT_DATA = Path(__file__).with_name("piko-simulator.json")
MEASUREMENTS = (
    "current_power", "total_energy", "daily_energy",
    "string1_voltage", "l1_voltage", "string1_current", "l1_power",
    "string2_voltage", "l2_voltage", "string2_current", "l2_power",
    "string3_voltage", "l3_voltage", "string3_current", "l3_power",
)
BA_MEASUREMENTS = (
    "solar_generator_power", "consumption_phase_1",
    "consumption_phase_2", "consumption_phase_3",
)
INTEGER_MEASUREMENTS = set(MEASUREMENTS) - {
    "daily_energy", "string1_current", "string2_current", "string3_current",
}


def load_data(path: Path) -> dict[str, str | int | float]:
    """Read and validate the fixture on every request so edits apply live."""
    with path.open(encoding="utf-8") as fixture:
        data = json.load(fixture)
    if not isinstance(data, dict):
        raise ValueError("Fixture must be a JSON object")
    for key in ("serial", "model", "status"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"{key} must be a nonempty string")
    for key in (*MEASUREMENTS, *BA_MEASUREMENTS):
        value = data.get(key)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            raise ValueError(f"{key} must be a finite, nonnegative number")
        if key in INTEGER_MEASUREMENTS and not isinstance(value, int):
            raise ValueError(f"{key} must be an integer for the legacy parser")
    return data


def render_page(path: str, data: dict[str, str | int | float]) -> str:
    """Match the library's positional XPath selectors, not an actual device UI."""
    if path == "/Solar2.fhtml":
        serial = escape(str(data["serial"]))
        model = escape(str(data["model"]))
        content = (
            "<font><table><tr><td>Device</td></tr>"
            f"<tr><td></td><td></td><td>{serial}</td></tr></table></font>"
            "<table><tr><td>Model</td></tr>"
            f"<tr><td></td><td><font>{model}</font></td></tr></table>"
        )
    elif path == "/index.fhtml":
        cells = "".join(
            f'<tr><td bgcolor="#FFFFFF">{data[key]}</td></tr>'
            for key in MEASUREMENTS
        )
        status = escape(str(data["status"]))
        content = (
            f"<font><table>{cells}</table><table>"
            + "<tr><td></td></tr>" * 7
            + f"<tr><td></td><td></td><td>{status}</td></tr></table></font>"
        )
    elif path == "/BA.fhtml":
        values = [0, 0, 0, 0, 0, data["solar_generator_power"], 0, 0]
        values.extend(data[key] for key in BA_MEASUREMENTS[1:])
        content = "".join(f"<b>{value}W</b>" for value in values)
    else:
        raise ValueError(f"Unsupported inverter path: {path}")
    return f"<html><body><form>{content}</form></body></html>"


class PikoHandler(BaseHTTPRequestHandler):
    """Handle authenticated, read-only inverter requests."""

    def __init__(
        self, *args, data_file: Path, authorization: str, **kwargs
    ) -> None:
        """Attach simulator settings before handling the request."""
        self.data_file = data_file
        self.authorization = authorization
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:
        """Return synthetic HTML or an explicit HTTP error."""
        if self.headers.get("Authorization") != self.authorization:
            self.send_response(HTTPStatus.UNAUTHORIZED)
            self.send_header("WWW-Authenticate", 'Basic realm="Piko simulator"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path not in ("/Solar2.fhtml", "/index.fhtml", "/BA.fhtml"):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            data = load_data(self.data_file)
        except (OSError, ValueError) as err:
            LOGGER.error("Cannot load simulator fixture: %s", err)
            self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "Invalid simulator fixture")
            return
        body = render_page(self.path, data).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Send HTTP request logs through standard logging."""
        LOGGER.info("%s %s", self.client_address[0], format % args)


def make_server(
    host: str, port: int, data_file: Path,
    username: str = "pvserver", password: str = "simulator",
) -> ThreadingHTTPServer:
    """Create a server with development-only Basic authentication."""
    credentials = base64.b64encode(f"{username}:{password}".encode()).decode("ascii")
    handler = partial(
        PikoHandler, data_file=data_file, authorization=f"Basic {credentials}"
    )
    return ThreadingHTTPServer((host, port), handler)


def stop_on_signal(_signum: int, _frame: object) -> None:
    """Exit cleanly when the container runtime stops its PID 1 process."""
    LOGGER.info("Stopping simulated inverter")
    raise SystemExit(0)


def main() -> None:
    """Start the localhost-only simulator."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    load_data(args.data)
    signal.signal(signal.SIGTERM, stop_on_signal)
    signal.signal(signal.SIGINT, stop_on_signal)
    with make_server(args.host, args.port, args.data) as server:
        LOGGER.info("Synthetic Piko listening on http://%s:%s", args.host, args.port)
        server.serve_forever()


if __name__ == "__main__":
    main()

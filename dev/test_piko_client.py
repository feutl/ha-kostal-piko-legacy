"""Test the integration-owned parser and HTTP client without installing packages."""

import asyncio
import unittest

from aiohttp import ClientSession, web
from homeassistant.const import __version__ as HA_VERSION

from custom_components.kostal.client import (
    PikoAuthError, PikoClient, PikoError, PikoParseError,
    normalize_host, parse_ba, parse_info, parse_measurements,
)

INFO = (
    "<html><body><form><font><table><tr><td>Device</td></tr>"
    "<tr><td></td><td></td><td>SERIAL-TEST</td></tr></table></font>"
    "<table><tr><td>Model</td></tr><tr><td></td><td><font>PIKO &amp; Test</font>"
    "</td></tr></table></form></body></html>"
)


def measurements(count: int = 15, *, text: str = "12", status: str = "running") -> str:
    """Generate synthetic legacy HTML with unambiguous positional values."""
    return (
        "<html><body><form><font><table>"
        + "".join(
            f'<tr><td bgcolor="#FFFFFF">{text if index == 0 else index + 1}</td></tr>'
            for index in range(count)
        )
        + "</table><table>"
        + "<tr><td></td></tr>" * 7
        + f"<tr><td></td><td></td><td>{status}</td></tr>"
        + "</table></font></form></body></html>"
    )


def ba_page(value: str = "0") -> str:
    """Generate the optional BA table, including zero and signed power."""
    return "<html><body>" + "".join(f"<b>{value}W</b>" for _ in range(11)) + "</body></html>"


class ParserTests(unittest.TestCase):
    """Verify page contracts independently of network behavior."""

    def test_identity(self) -> None:
        """Preserve serial and decode nested/escaped model text."""
        info = parse_info(INFO)
        self.assertEqual(info.serial, "SERIAL-TEST")
        self.assertEqual(info.model, "PIKO & Test")

    def test_all_layouts(self) -> None:
        """Cover all known string/phase layouts with exact positions."""
        expected = {
            7: ["current_power", "total_energy", "daily_energy", "string1_voltage",
                "l1_voltage", "string1_current", "l1_power"],
            9: ["current_power", "total_energy", "daily_energy", "string1_voltage",
                "l1_voltage", "string1_current", "l1_power", "string2_voltage",
                "string2_current"],
            11: ["current_power", "total_energy", "daily_energy", "string1_voltage",
                 "l1_voltage", "string1_current", "l1_power", "string2_voltage",
                 "l2_voltage", "string2_current", "l2_power"],
            13: ["current_power", "total_energy", "daily_energy", "string1_voltage",
                 "l1_voltage", "string1_current", "l1_power", "string2_voltage",
                 "l2_voltage", "string2_current", "l2_power", "l3_voltage", "l3_power"],
            15: ["current_power", "total_energy", "daily_energy", "string1_voltage",
                 "l1_voltage", "string1_current", "l1_power", "string2_voltage",
                 "l2_voltage", "string2_current", "l2_power", "string3_voltage",
                 "l3_voltage", "string3_current", "l3_power"],
        }
        for count, names in expected.items():
            with self.subTest(count=count):
                values = parse_measurements(measurements(count))
                self.assertEqual(values["status"], "running")
                self.assertEqual(set(values), {*names, "status"})
                for index, name in enumerate(names):
                    self.assertEqual(values[name], 12 if index == 0 else index + 1)
                    self.assertIsInstance(
                        values[name], float if name.endswith("_current") or name == "daily_energy" else int
                    )

    def test_nested_and_optional_tags(self) -> None:
        """Handle presentation markup, tbody, and omitted td/tr endings."""
        source = measurements().replace(
            '<td bgcolor="#FFFFFF">12</td>', '<td bgcolor="#ffffff"><span>12</span></td>'
        ).replace("<table>", "<table><tbody>").replace("</table>", "</tbody></table>")
        self.assertEqual(parse_measurements(source)["current_power"], 12)
        self.assertEqual(
            parse_measurements(measurements().replace("</td>", "").replace("</tr>", ""))["l3_power"],
            15,
        )
        self.assertEqual(
            parse_measurements(
                measurements().replace("<html><body>", "").replace("</body></html>", "")
            )["current_power"],
            12,
        )

    def test_night_and_placeholder(self) -> None:
        """Keep legitimate zero production and the legacy unavailable-cell marker."""
        for value in ("0", "x x x"):
            with self.subTest(value=value):
                self.assertEqual(parse_measurements(measurements(text=value))["current_power"], 0)

    def test_invalid_measurements(self) -> None:
        """Do not manufacture success for invalid pages or numbers."""
        for source in (
            "", "<html><body>Login</body></html>", measurements(8),
            measurements(text="NaN"), measurements(text="inf"),
            measurements(text="broken"), measurements(text="1.5"),
            measurements(status=""),
        ):
            with self.subTest(source=source[:35]):
                with self.assertRaises(PikoParseError):
                    parse_measurements(source)

    def test_invalid_identity(self) -> None:
        """Reject missing and blank registry identifiers."""
        for source in ("", INFO.replace("SERIAL-TEST", ""), INFO.replace("<font>PIKO &amp; Test</font>", "")):
            with self.subTest(source=source[:35]):
                with self.assertRaises(PikoParseError):
                    parse_info(source)

    def test_ba(self) -> None:
        """Preserve exact zero and negative consumption, and optional absence."""
        for text, expected in (("0", 0.0), ("-12.5", -12.5), ("350.5", 350.5)):
            values = parse_ba(ba_page(text))
            self.assertEqual(len(values), 4)
            self.assertEqual(set(values.values()), {expected})
        self.assertEqual(parse_ba("<html><body>No BA</body></html>"), {})

    def test_invalid_ba(self) -> None:
        """Reject incomplete, nonnumeric, nonfinite, or wrongly unitized BA values."""
        for source in ("<b>1W</b>", ba_page("NaN"), ba_page("oops"), ba_page().replace("W", "V")):
            with self.subTest(source=source[:35]):
                with self.assertRaises(PikoParseError):
                    parse_ba(source)

    def test_deep_page(self) -> None:
        """Reject excessive HTML nesting before recursive tree traversal."""
        with self.assertRaises(PikoParseError):
            parse_measurements("<div>" * 130)

    def test_host_validation(self) -> None:
        """Keep credentials out of URLs and reject unsupported URL forms."""
        self.assertEqual(normalize_host(" http://127.0.0.1:8080/ "), "http://127.0.0.1:8080")
        for host in (
            "127.0.0.1", "ftp://example.com", "http://", "http://host:0",
            "http://host:bad", "http://user:secret@host", "http://host?query=1",
            "http://host#fragment", "http://[",
        ):
            with self.subTest(host=host):
                with self.assertRaises(PikoError):
                    normalize_host(host)

class ClientTests(unittest.IsolatedAsyncioTestCase):
    """Exercise real HTTP, not mocked client methods."""

    async def asyncSetUp(self) -> None:
        """Start a controlled local inverter and client session."""
        self.pages = {
            "/Solar2.fhtml": INFO, "/index.fhtml": measurements(), "/BA.fhtml": ba_page(),
        }
        self.statuses: dict[str, int] = {}
        self.delay = 0.0
        self.calls: list[str] = []
        app = web.Application()
        app.router.add_get("/{page}", self.handle)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.url = f"http://127.0.0.1:{self.runner.addresses[0][1]}"
        self.session = ClientSession()
        self.client = PikoClient(self.session, self.url, "pvserver", "simulator")

    async def asyncTearDown(self) -> None:
        """Release all HTTP resources even after failed assertions."""
        await self.session.close()
        await self.runner.cleanup()

    async def handle(self, request: web.Request) -> web.Response:
        """Serve controlled authenticated responses."""
        self.calls.append(request.path)
        if request.headers.get("Authorization") != "Basic cHZzZXJ2ZXI6c2ltdWxhdG9y":
            return web.Response(status=401)
        if self.delay:
            await asyncio.sleep(self.delay)
        return web.Response(
            status=self.statuses.get(request.path, 200),
            text=self.pages.get(request.path, ""), content_type="text/html",
        )

    async def test_success_and_refresh(self) -> None:
        """Read all values and identity once, then receive changed measurements."""
        first = await self.client.async_update()
        self.assertEqual(first.values["current_power"], 12)
        self.assertEqual(first.ba_values["consumption_phase_1"], 0)
        self.pages["/index.fhtml"] = measurements(text="99")
        second = await self.client.async_update()
        self.assertEqual(second.values["current_power"], 99)
        self.assertEqual(self.calls.count("/Solar2.fhtml"), 1)

    async def test_wrong_credentials(self) -> None:
        """Authentication failures are explicit and safe for HA reauthentication."""
        client = PikoClient(self.session, self.url, "pvserver", "wrong")
        with self.assertRaises(PikoAuthError):
            await client.async_update()

    async def test_invalid_credentials(self) -> None:
        """Reject unsupported credentials explicitly without exposing them."""
        for username, password in (("bad:user", "secret"), ("user", "\u2603")):
            with self.subTest(username=username):
                with self.assertRaises(PikoError):
                    PikoClient(self.session, self.url, username, password)

    async def test_status_errors_and_recovery(self) -> None:
        """Reject errors and redirects without retaining cached readings."""
        await self.client.async_update()
        for status in (301, 302, 404, 500):
            with self.subTest(status=status):
                self.statuses["/index.fhtml"] = status
                with self.assertRaises(PikoError):
                    await self.client.async_update()
        self.statuses.clear()
        self.assertEqual((await self.client.async_update()).values["current_power"], 12)

    async def test_authentication_on_each_page(self) -> None:
        """Propagate rejected credentials from standard and BA endpoints."""
        for path in ("/index.fhtml", "/BA.fhtml"):
            with self.subTest(path=path):
                self.statuses[path] = 403
                with self.assertRaises(PikoAuthError):
                    await self.client.async_update()
                self.statuses.clear()

    async def test_optional_ba_and_recovery(self) -> None:
        """Missing, malformed and failing BA never reuse old optional readings."""
        await self.client.async_update()
        self.statuses["/BA.fhtml"] = 404
        self.assertEqual((await self.client.async_update()).ba_values, {})
        self.statuses["/BA.fhtml"] = 500
        with self.assertLogs("custom_components.kostal.client", level="WARNING"):
            self.assertEqual((await self.client.async_update()).ba_values, {})
        self.statuses.clear()
        self.pages["/BA.fhtml"] = "<b>broken</b>"
        with self.assertLogs("custom_components.kostal.client", level="WARNING"):
            self.assertEqual((await self.client.async_update()).ba_values, {})
        self.pages["/BA.fhtml"] = ba_page("15")
        self.assertEqual((await self.client.async_update()).ba_values["consumption_phase_3"], 15)

    async def test_connection_failure(self) -> None:
        """A stopped HTTP server raises rather than returning an old snapshot."""
        await self.client.async_update()
        await self.runner.cleanup()
        with self.assertRaises(PikoError):
            await self.client.async_update()

    async def test_timeout(self) -> None:
        """Enforce a bounded request timeout."""
        self.delay = 0.2
        client = PikoClient(self.session, self.url, "pvserver", "simulator", timeout=0.03)
        with self.assertRaises(PikoError):
            await client.async_update()

    async def test_large_page(self) -> None:
        """Reject an oversized response before parsing."""
        self.pages["/Solar2.fhtml"] = "x" * (1024 * 1024 + 1)
        with self.assertRaises(PikoParseError):
            await self.client.async_get_info()


if __name__ == "__main__":
    print(f"Testing integration client on Home Assistant {HA_VERSION}", flush=True)
    unittest.main(verbosity=2)

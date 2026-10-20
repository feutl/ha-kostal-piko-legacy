"""Integration-owned HTTP client for the legacy Piko web interface."""

import base64
import logging
import math
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urlsplit

import aiohttp

_LOGGER = logging.getLogger(__name__)
_MAX_PAGE_BYTES = 1024 * 1024

type Reading = int | float | str


class PikoError(Exception):
    """An inverter request or page could not be processed."""


class PikoAuthError(PikoError):
    """The inverter rejected the configured credentials."""


class PikoParseError(PikoError):
    """The inverter returned an unsupported or malformed page."""


@dataclass
class _Element:
    """Small HTML tree retaining cell order and nested text."""

    tag: str
    attrs: dict[str, str | None] = field(default_factory=dict)
    children: list[_Element] = field(default_factory=list)
    parts: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        """Return text collected from this element and its descendants."""
        return "".join(self.parts).strip()

    def find_all(self, tag: str) -> list[_Element]:
        """Return matching descendants in document order."""
        result = []
        for child in self.children:
            if child.tag == tag:
                result.append(child)
            result.extend(child.find_all(tag))
        return result

    def child(self, tag: str, index: int = 0) -> _Element:
        """Select a direct child, accepting an explicit table body."""
        children = self.children
        if tag == "tr":
            children = [
                row
                for child in children
                for row in (child.children if child.tag == "tbody" else [child])
            ]
        matches = [child for child in children if child.tag == tag]
        try:
            return matches[index]
        except IndexError as err:
            raise PikoParseError("Required inverter table cell is missing") from err


class _Page(HTMLParser):
    """Read legacy HTML using only the Python standard library."""

    def __init__(self, source: str) -> None:
        """Parse a page, including commonly omitted cell and row end tags."""
        super().__init__(convert_charrefs=True)
        self.root = _Element("document")
        self.stack = [self.root]
        self.feed(source)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Collect elements and close optional table end tags."""
        if tag in ("td", "th", "tr"):
            for index in range(len(self.stack) - 1, 0, -1):
                if self.stack[index].tag == "table":
                    break
                if self.stack[index].tag in (("td", "th") if tag != "tr" else ("tr",)):
                    del self.stack[index:]
                    break
        element = _Element(tag, dict(attrs))
        if len(self.stack) >= 128:
            raise PikoParseError("Inverter HTML nesting exceeds the limit")
        self.stack[-1].children.append(element)
        if tag not in {
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        }:
            self.stack.append(element)

    def handle_endtag(self, tag: str) -> None:
        """Close the matching element even when optional tags were omitted."""
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        """Retain descendant text without depending on presentation tags."""
        for element in self.stack:
            element.parts.append(data)


@dataclass(frozen=True)
class PikoInfo:
    """Stable device identity used by the device and entity registries."""

    serial: str
    model: str


@dataclass(frozen=True)
class PikoSnapshot:
    """One successful standard-page poll and optional BA measurements."""

    info: PikoInfo
    values: dict[str, Reading]
    ba_values: dict[str, Reading]


def normalize_host(host: str) -> str:
    """Validate an HTTP origin or base path without embedded credentials."""
    host = host.strip().rstrip("/")
    try:
        url = urlsplit(host)
        port = url.port
    except ValueError as err:
        raise PikoError("Invalid inverter URL") from err
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or url.username is not None
        or url.password is not None
        or url.query
        or url.fragment
        or (port is not None and port == 0)
    ):
        raise PikoError("Use an http:// or https:// inverter URL without credentials")
    return host


def parse_info(source: str) -> PikoInfo:
    """Read the identity page's serial and model table cells."""
    form = _form(_Page(source))
    serial = form.child("font").child("table").child("tr", 1).child("td", 2).text
    model = form.child("table").child("tr", 1).child("td", 1).child("font").text
    if not serial or not model:
        raise PikoParseError("Inverter serial or model is empty")
    return PikoInfo(serial, model)


def _form(page: _Page) -> _Element:
    """Locate the inverter form even if optional html/body tags are omitted."""
    forms = page.root.find_all("form")
    if not forms:
        raise PikoParseError("Inverter form is missing")
    return forms[0]


def _number(text: str, *, integer: bool = False) -> int | float:
    """Convert a reading without turning malformed or nonfinite values into zero."""
    if text.strip() == "x x x":
        return 0
    try:
        value = float(text)
        if not math.isfinite(value) or (integer and not value.is_integer()):
            raise ValueError
        return int(value) if integer else value
    except ValueError as err:
        raise PikoParseError("Invalid numeric inverter reading") from err


def parse_measurements(source: str) -> dict[str, Reading]:
    """Decode all five known single/two/three-string and phase layouts."""
    page = _Page(source)
    cells = [
        cell.text
        for cell in page.root.find_all("td")
        if (cell.attrs.get("bgcolor") or "").upper() == "#FFFFFF"
    ]
    names = [
        "current_power",
        "total_energy",
        "daily_energy",
        "string1_voltage",
        "l1_voltage",
        "string1_current",
        "l1_power",
    ]
    match len(cells):
        case 7:
            pass
        case 9:
            names += ["string2_voltage", "string2_current"]
        case 11 | 13 | 15:
            names += ["string2_voltage", "l2_voltage", "string2_current", "l2_power"]
            if len(cells) == 13:
                names += ["l3_voltage", "l3_power"]
            elif len(cells) == 15:
                names += ["string3_voltage", "l3_voltage", "string3_current", "l3_power"]
        case _:
            raise PikoParseError(f"Unsupported inverter layout: {len(cells)} readings")
    values: dict[str, Reading] = {
        name: _number(text, integer=name != "daily_energy" and not name.endswith("_current"))
        for name, text in zip(names, cells, strict=True)
    }
    status = _form(page).child("font").child("table", 1).child("tr", 7).child("td", 2).text
    if not status:
        raise PikoParseError("Inverter status is empty")
    values["status"] = status
    return values


def parse_ba(source: str) -> dict[str, Reading]:
    """Read optional BA power values, preserving zero and signed consumption."""
    cells = _Page(source).root.find_all("b")
    if not cells:
        return {}
    values: dict[str, Reading] = {}
    for name, index in (
        ("solar_generator_power", 5),
        ("consumption_phase_1", 8),
        ("consumption_phase_2", 9),
        ("consumption_phase_3", 10),
    ):
        if len(cells) <= index or not cells[index].text.endswith("W"):
            raise PikoParseError("Incomplete or unsupported BA measurements")
        values[name] = _number(cells[index].text[:-1].strip())
    return values


class PikoClient:
    """Poll an inverter through HA's shared asynchronous HTTP session."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str,
        password: str,
        *,
        timeout: float = 15,
    ) -> None:
        """Keep credentials separate from the URL and enforce bounded requests."""
        self._session = session
        self._host = normalize_host(host)
        if ":" in username:
            raise PikoError("Inverter username cannot contain a colon")
        try:
            credentials = base64.b64encode(f"{username}:{password}".encode("latin-1")).decode(
                "ascii"
            )
        except UnicodeEncodeError as err:
            raise PikoError("Inverter credentials must use Latin-1 characters") from err
        self._headers = {"Authorization": f"Basic {credentials}"}
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._info: PikoInfo | None = None

    async def _read(self, path: str, *, optional: bool = False) -> str | None:
        """Fetch a bounded page without following redirects or logging secrets."""
        try:
            async with self._session.get(
                self._host + path,
                headers=self._headers,
                timeout=self._timeout,
                allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    raise PikoAuthError("Inverter rejected the configured credentials")
                if optional and response.status == 404:
                    _LOGGER.debug("Inverter has no optional BA page")
                    return None
                if response.status != 200:
                    raise PikoError(f"Inverter {path} returned HTTP {response.status}")
                content = bytearray()
                async for chunk in response.content.iter_chunked(16384):
                    content.extend(chunk)
                    if len(content) > _MAX_PAGE_BYTES:
                        raise PikoParseError("Inverter page exceeds the size limit")
                try:
                    return content.decode(response.charset or "utf-8", errors="replace")
                except LookupError as err:
                    raise PikoParseError("Unsupported inverter page encoding") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PikoError(f"Inverter request failed ({type(err).__name__})") from err

    async def async_get_info(self) -> PikoInfo:
        """Fetch identity once per client, requiring a valid identity page."""
        if self._info is None:
            source = await self._read("/Solar2.fhtml")
            if source is None:
                raise PikoParseError("Missing inverter identity page")
            self._info = parse_info(source)
        return self._info

    async def async_update(self) -> PikoSnapshot:
        """Return fresh data or raise; never reuse readings after a failed poll."""
        info = await self.async_get_info()
        source = await self._read("/index.fhtml")
        if source is None:
            raise PikoParseError("Missing inverter measurements")
        values = parse_measurements(source)
        ba_values: dict[str, Reading] = {}
        try:
            ba_source = await self._read("/BA.fhtml", optional=True)
            if ba_source is not None:
                ba_values = parse_ba(ba_source)
                if not ba_values:
                    _LOGGER.debug("Optional BA page contains no measurements")
        except PikoAuthError:
            raise
        except PikoError as err:
            _LOGGER.warning("Optional BA readings unavailable: %s", err)
        return PikoSnapshot(info, values, ba_values)

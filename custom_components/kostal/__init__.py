"""The Kostal PIKO inverter sensor integration."""

import logging
from datetime import timedelta
from typing import Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.config_entries import SOURCE_IMPORT, ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_MONITORED_CONDITIONS,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_USERNAME,
    Platform,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import PikoAuthError, PikoClient, PikoError, PikoSnapshot
from .const import (
    CONF_POLL_INTERVAL,
    CONF_REQUEST_TIMEOUT,
    DEFAULT_NAME,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_REQUEST_TIMEOUT,
    DOMAIN,
    MAX_POLL_INTERVAL,
    MAX_REQUEST_TIMEOUT,
    MIN_POLL_INTERVAL,
    MIN_REQUEST_TIMEOUT,
    SENSOR_TYPES,
)

_LOGGER = logging.getLogger(__name__)
__version__ = "2.0.0-alpha.1"
VERSION = __version__
type KostalConfigEntry = ConfigEntry[KostalDataUpdateCoordinator]

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
                vol.Required(CONF_USERNAME): cv.string,
                vol.Required(CONF_PASSWORD): cv.string,
                vol.Required(CONF_HOST): cv.string,
                vol.Required(CONF_MONITORED_CONDITIONS): vol.All(
                    cv.ensure_list, [vol.In(list(SENSOR_TYPES))]
                ),
                vol.Optional(CONF_POLL_INTERVAL, default=DEFAULT_POLL_INTERVAL): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_POLL_INTERVAL, max=MAX_POLL_INTERVAL)
                ),
                vol.Optional(CONF_REQUEST_TIMEOUT, default=DEFAULT_REQUEST_TIMEOUT): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_REQUEST_TIMEOUT, max=MAX_REQUEST_TIMEOUT)
                ),
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Import YAML configuration through the normal config flow."""
    if DOMAIN in config:
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN, context={"source": SOURCE_IMPORT}, data=dict(config[DOMAIN])
            )
        )
    return True


@callback
def async_get_entry_serial(hass: HomeAssistant, entry: ConfigEntry) -> str | None:
    """Recover legacy device identity even when its config entry is offline."""
    if entry.unique_id is not None:
        return entry.unique_id
    for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
        for domain, serial in device.identifiers:
            if domain == DOMAIN:
                return serial
    return None


async def async_setup_entry(hass: HomeAssistant, entry: KostalConfigEntry) -> bool:
    """Fetch initial data and finish platform setup before marking the entry loaded."""
    conf = {**entry.data, **entry.options}
    try:
        client = PikoClient(
            async_get_clientsession(hass),
            conf[CONF_HOST],
            conf[CONF_USERNAME],
            conf[CONF_PASSWORD],
            timeout=conf.get(CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT),
        )
    except PikoError as err:
        raise ConfigEntryError(str(err)) from err
    coordinator = KostalDataUpdateCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    serial = coordinator.data.info.serial
    expected_serial = async_get_entry_serial(hass, entry)
    if expected_serial is not None and expected_serial != serial:
        raise ConfigEntryError("Inverter identity changed; reconfigure the original device")
    if any(
        other.entry_id != entry.entry_id and async_get_entry_serial(hass, other) == serial
        for other in hass.config_entries.async_entries(DOMAIN)
    ):
        raise ConfigEntryError("This inverter is already configured")
    if entry.unique_id is None:
        hass.config_entries.async_update_entry(entry, unique_id=serial)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR])
    _LOGGER.info("Started Kostal %s", __version__)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KostalConfigEntry) -> bool:
    """Unload the sensor platform and its coordinator subscriptions."""
    return await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR])


class KostalDataUpdateCoordinator(DataUpdateCoordinator[PikoSnapshot]):
    """Manage fresh inverter readings and availability for one config entry."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: PikoClient,
    ) -> None:
        """Associate polling and cleanup with this entry."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(
                seconds=entry.options.get(
                    CONF_POLL_INTERVAL, entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)
                )
            ),
        )
        self.client = client

    async def _async_update_data(self) -> PikoSnapshot:
        """Translate expected client failures into HA availability errors."""
        try:
            return await self.client.async_update()
        except PikoAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except PikoError as err:
            raise UpdateFailed(str(err)) from err

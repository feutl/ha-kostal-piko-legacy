"""Configuration, reconfiguration, and options for legacy Kostal Piko devices."""

import logging
from typing import Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_MONITORED_CONDITIONS,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_USERNAME,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import slugify

from . import async_get_entry_serial
from .client import PikoAuthError, PikoClient, PikoError, PikoSnapshot, normalize_host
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
DEFAULT_MONITORED_CONDITIONS = ["current_power", "total_energy", "daily_energy", "status"]


def _settings_schema(defaults: dict[str, Any]) -> dict:
    """Use the same validated ranges for initial setup and subsequent options."""
    return {
        vol.Optional(
            CONF_POLL_INTERVAL,
            default=defaults.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
        ): vol.All(vol.Coerce(int), vol.Range(min=MIN_POLL_INTERVAL, max=MAX_POLL_INTERVAL)),
        vol.Optional(
            CONF_REQUEST_TIMEOUT,
            default=defaults.get(CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT),
        ): vol.All(vol.Coerce(int), vol.Range(min=MIN_REQUEST_TIMEOUT, max=MAX_REQUEST_TIMEOUT)),
    }


def _sensor_choices(snapshot: PikoSnapshot | None) -> dict[str, str]:
    """Explain unsupported or currently missing readings without hiding old selections."""
    detected = snapshot.values.keys() | snapshot.ba_values.keys() if snapshot else set()
    return {
        key: str(description[0])
        + (" (not detected; unavailable)" if snapshot and key not in detected else "")
        for key, description in SENSOR_TYPES.items()
    }


class KostalConfigFlow(ConfigFlow, domain=DOMAIN):
    """Validate connection and identity before creating or changing an entry."""

    VERSION = 1

    def __init__(self) -> None:
        """Retain validated connection data while the user selects sensors."""
        self._connection: dict[str, Any] = {}
        self._snapshot: PikoSnapshot | None = None
        self._title = DEFAULT_NAME

    async def _validate(
        self,
        data: dict[str, Any],
        *,
        entry: ConfigEntry | None = None,
    ) -> tuple[PikoSnapshot | None, dict[str, str]]:
        """Check full page parsing, duplicate origins, and unchanged device identity."""
        try:
            host = normalize_host(data[CONF_HOST])
            for other in self._async_current_entries():
                if other is not entry and normalize_host(other.data[CONF_HOST]) == host:
                    return None, {"base": "host_exists"}
            client = PikoClient(
                async_get_clientsession(self.hass),
                host,
                data[CONF_USERNAME],
                data[CONF_PASSWORD],
                timeout=data.get(CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT),
            )
            snapshot = await client.async_update()
        except PikoAuthError:
            return None, {"base": "invalid_auth"}
        except PikoError as err:
            _LOGGER.warning("Inverter validation failed: %s", err)
            return None, {"base": "could_not_connect"}
        if entry is not None:
            expected = async_get_entry_serial(self.hass, entry)
            if expected is None:
                return None, {"base": "identity_unavailable"}
            if snapshot.info.serial != expected:
                return None, {"base": "wrong_device"}
        for other in self._async_current_entries():
            if (
                other is not entry
                and async_get_entry_serial(self.hass, other) == snapshot.info.serial
            ):
                return None, {"base": "already_configured"}
        data[CONF_HOST] = host
        return snapshot, {}

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Connect first, then offer sensor choices annotated with actual capabilities."""
        errors: dict[str, str] = {}
        if user_input is not None:
            snapshot, errors = await self._validate(user_input)
            if snapshot is not None:
                self._title = slugify(user_input.get(CONF_NAME, DEFAULT_NAME))
                self._connection = {
                    key: value
                    for key, value in user_input.items()
                    if key not in (CONF_NAME, CONF_MONITORED_CONDITIONS)
                }
                self._snapshot = snapshot
                await self.async_set_unique_id(snapshot.info.serial)
                self._abort_if_unique_id_configured()
                # Existing YAML and programmatic callers already supply a selection.
                if CONF_MONITORED_CONDITIONS in user_input:
                    return await self.async_step_sensors(
                        {CONF_MONITORED_CONDITIONS: user_input[CONF_MONITORED_CONDITIONS]}
                    )
                return await self.async_step_sensors()
        defaults = user_input or {}
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
                    vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "http://")): str,
                    vol.Required(
                        CONF_USERNAME, default=defaults.get(CONF_USERNAME, "pvserver")
                    ): str,
                    vol.Required(CONF_PASSWORD): str,
                    **_settings_schema(defaults),
                }
            ),
            errors=errors,
        )

    async def async_step_sensors(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Create the entry without discarding explicitly selected optional sensors."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._title,
                data={**self._connection, **user_input},
            )
        return self.async_show_form(
            step_id="sensors",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_MONITORED_CONDITIONS,
                        default=DEFAULT_MONITORED_CONDITIONS,
                    ): cv.multi_select(_sensor_choices(self._snapshot)),
                }
            ),
        )

    async def async_step_import(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        """Validate YAML imports through the same connection and identity checks."""
        return await self.async_step_user(user_input)

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Change address or credentials only when they still identify the same inverter."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            conf = {**entry.data, **entry.options, **user_input}
            snapshot, errors = await self._validate(conf, entry=entry)
            if snapshot is not None:
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=snapshot.info.serial,
                    data_updates={
                        key: conf[key] for key in (CONF_HOST, CONF_USERNAME, CONF_PASSWORD)
                    },
                )
        defaults = {**entry.data, **(user_input or {})}
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=defaults[CONF_HOST]): str,
                    vol.Required(CONF_USERNAME, default=defaults[CONF_USERNAME]): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Ask for replacement credentials after authentication is rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Reauthenticate without changing the inverter identity or selected sensors."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            conf = {**entry.data, **entry.options, **user_input}
            snapshot, errors = await self._validate(conf, entry=entry)
            if snapshot is not None:
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=snapshot.info.serial,
                    data_updates=user_input,
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> KostalOptionsFlow:
        """Use HA's entry-bound automatic reload helper."""
        return KostalOptionsFlow()


class KostalOptionsFlow(OptionsFlowWithReload):
    """Update selected sensors and bounded network settings, then reload automatically."""

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Show last-known capabilities and preserve settings not edited here."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={**self.config_entry.options, **user_input},
            )
        conf = {**self.config_entry.data, **self.config_entry.options}
        coordinator = getattr(self.config_entry, "runtime_data", None)
        snapshot = coordinator.data if coordinator else None
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_MONITORED_CONDITIONS,
                        default=conf.get(CONF_MONITORED_CONDITIONS, DEFAULT_MONITORED_CONDITIONS),
                    ): cv.multi_select(_sensor_choices(snapshot)),
                    **_settings_schema(conf),
                }
            ),
        )

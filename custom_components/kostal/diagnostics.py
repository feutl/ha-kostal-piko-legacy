"""Allowlisted diagnostics without addresses, credentials, identity, or raw pages."""

from typing import Any

from homeassistant.core import HomeAssistant

from . import VERSION, KostalConfigEntry
from .const import (
    CONF_POLL_INTERVAL,
    CONF_REQUEST_TIMEOUT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_REQUEST_TIMEOUT,
    SENSOR_TYPES,
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: KostalConfigEntry,
) -> dict[str, Any]:
    """Export only operational metadata; never serialize config or client objects."""
    coordinator = getattr(entry, "runtime_data", None)
    snapshot = coordinator.data if coordinator else None
    conf = {**entry.data, **entry.options}
    return {
        "integration_version": VERSION,
        "entry_state": entry.state.value,
        "settings": {
            CONF_POLL_INTERVAL: conf.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
            CONF_REQUEST_TIMEOUT: conf.get(CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT),
            "selected_sensors": sorted(
                set(conf.get("monitored_conditions", [])) & SENSOR_TYPES.keys()
            ),
        },
        "last_update_success": coordinator.last_update_success if coordinator else None,
        "last_error_type": (
            type(coordinator.last_exception).__name__
            if coordinator and coordinator.last_exception
            else None
        ),
        "detected_sensors": sorted(
            (snapshot.values.keys() | snapshot.ba_values.keys()) & SENSOR_TYPES.keys()
        )
        if snapshot
        else [],
        "ba_readings_available": bool(snapshot and snapshot.ba_values),
    }

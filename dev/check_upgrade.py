"""Replay a real 1.4.0 installation across processes and verify registry/statistics."""

import asyncio
from datetime import timedelta
import json
from pathlib import Path
import sys
from unittest.mock import patch

from homeassistant import bootstrap, loader
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder import statistics
from homeassistant.components.recorder.tasks import RecorderTask
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util


async def compile_energy(hass, start, readings):
    """Replay controlled energy history through HA's real recorder statistics engine."""
    recorder = get_instance(hass)
    await recorder.async_block_till_done()
    daily = "sensor.piko_daily_custom"
    total = "sensor.simulated_piko_total_energy"
    for entity_id in (daily, total):
        state = hass.states.get(entity_id)
        assert state is not None and state.attributes.get("state_class") == "total_increasing", state
        assert state.attributes["unit_of_measurement"] == "kWh", state
    replay = {
        entity_id: [
            State(
                entity_id, str(value), dict(hass.states.get(entity_id).attributes),
                last_changed=start + timedelta(seconds=10 + index * 60),
                last_updated=start + timedelta(seconds=10 + index * 60),
            )
            for index, value in enumerate(values)
        ]
        for entity_id, values in ((daily, readings["daily"]), (total, readings["total"]))
    }
    completed = hass.loop.create_future()

    class ReplayStatisticsTask(RecorderTask):
        """Finish only after compilation, avoiding queue-empty/active-task races."""

        def run(self, instance):
            """Run and propagate recorder-thread failures to the test event loop."""
            try:
                with patch(
                    "homeassistant.components.sensor.recorder.history.get_full_significant_states_with_session",
                    return_value=replay,
                ) as history_mock:
                    assert statistics.compile_statistics(instance, start, False)
                    assert history_mock.called, "Sensor history was not requested"
            except Exception as err:
                hass.loop.call_soon_threadsafe(completed.set_exception, err)
            else:
                hass.loop.call_soon_threadsafe(completed.set_result, None)

    recorder.queue_task(ReplayStatisticsTask())
    await asyncio.wait_for(completed, timeout=30)

    def read_statistics():
        """Read statistics committed by the recorder thread."""
        return {
            entity_id: statistics.get_last_short_term_statistics(
                hass, 1, entity_id, False, {"state", "sum"},
            )[entity_id][0]
            for entity_id in (daily, total)
        }
    return await recorder.async_add_executor_job(read_statistics)


async def main():
    """Run one side of the upgrade with the same persistent configuration and DB."""
    phase = sys.argv[1]
    directory = Path("/config/upgrade")
    directory.mkdir(exist_ok=True)
    link = directory / "custom_components"
    if link.is_symlink():
        link.unlink()
    link.symlink_to(
        "/legacy/custom_components" if phase == "legacy" else "/config/custom_components",
        target_is_directory=True,
    )
    expected_path = directory / "expected.json"
    hass = HomeAssistant(str(directory))
    loader.async_setup(hass)
    try:
        assert await bootstrap.async_from_config_dict(
            {
                "homeassistant": {"name": "Upgrade regression"},
                "recorder": {"commit_interval": 0},
            }, hass,
        ) is not None
        await hass.async_start()
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        if phase == "legacy":
            from custom_components.kostal import VERSION
            from custom_components.kostal.const import SENSOR_TYPES
            assert VERSION == "1.4.0", VERSION
            flow = await hass.config_entries.flow.async_init(
                "kostal", context={"source": "user"},
            )
            result = await hass.config_entries.flow.async_configure(
                flow["flow_id"], {
                    "name": "Simulated Piko", "host": "http://127.0.0.1:8080",
                    "username": "pvserver", "password": "simulator",
                    "monitored_conditions": list(SENSOR_TYPES),
                },
            )
            assert result["type"] == "create_entry", result
            await hass.async_block_till_done()
            entry = result["result"]
            registry.async_update_entity(
                "sensor.simulated_piko_current_power", name="My custom solar output",
            )
            registry.async_update_entity(
                "sensor.simulated_piko_daily_energy", new_entity_id="sensor.piko_daily_custom",
            )
            registry.async_update_entity(
                "sensor.simulated_piko_string_3_current", disabled_by=er.RegistryEntryDisabler.USER,
            )
            await hass.async_block_till_done()
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
            start = (dt_util.utcnow() - timedelta(days=2)).replace(
                hour=0, minute=50, second=0, microsecond=0,
            )
            compiled = await compile_energy(
                hass, start, {"daily": [12.5, 13.5], "total": [12345, 12346]},
            )
            assert compiled["sensor.piko_daily_custom"]["sum"] == 1.0, compiled
            assert compiled["sensor.simulated_piko_total_energy"]["sum"] == 1.0, compiled
            expected_path.write_text(json.dumps({
                "entry_id": entry.entry_id,
                "entry_data": dict(entry.data),
                "entry_options": dict(entry.options),
                "start": start.isoformat(),
                "registry": {
                    entity.entity_id: {
                        "unique_id": entity.unique_id, "name": entity.name,
                        "disabled_by": entity.disabled_by, "device_id": entity.device_id,
                    }
                    for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
                },
            }), encoding="utf-8")
            print("PASS: actual 1.4.0 entry, custom names/IDs, disabled entity and energy sums persisted")
        else:
            expected = json.loads(expected_path.read_text(encoding="utf-8"))
            entry = hass.config_entries.async_get_entry(expected["entry_id"])
            assert entry is not None and entry.state.value == "loaded", entry
            assert dict(entry.data) == expected["entry_data"]
            assert dict(entry.options) == expected["entry_options"]
            actual = {
                entity.entity_id: {
                    "unique_id": entity.unique_id, "name": entity.name,
                    "disabled_by": entity.disabled_by, "device_id": entity.device_id,
                }
                for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            }
            assert actual == expected["registry"], (actual, expected["registry"])
            assert entry.unique_id == "SIMULATED-PIKO-0001"
            assert hass.states.get("sensor.piko_daily_custom").state == "12.5"
            assert hass.states.get("sensor.simulated_piko_current_power").attributes["friendly_name"] == "My custom solar output"
            disabled = hass.states.get("sensor.simulated_piko_string_3_current")
            assert disabled is None or disabled.state == "unavailable"
            print("PASS: 1.4.0 -> 2.0 restart preserves entry ID, entity IDs, custom names and disabled selections")
            start = dt_util.parse_datetime(expected["start"]) + timedelta(minutes=5)
            compiled = await compile_energy(
                hass, start, {"daily": [13.5, 0, 0.5], "total": [12346, 12347]},
            )
            assert compiled["sensor.piko_daily_custom"]["sum"] == 1.5, compiled
            assert compiled["sensor.simulated_piko_total_energy"]["sum"] == 2.0, compiled
            def read_hourly_statistics():
                """Verify hourly Energy-compatible totals, not just five-minute samples."""
                return {
                    entity_id: statistics.get_last_statistics(
                        hass, 1, entity_id, False, {"state", "sum"},
                    )[entity_id][0]
                    for entity_id in compiled
                }
            hourly = await get_instance(hass).async_add_executor_job(read_hourly_statistics)
            assert hourly["sensor.piko_daily_custom"]["sum"] == 1.5, hourly
            assert hourly["sensor.simulated_piko_total_energy"]["sum"] == 2.0, hourly
            print("PASS: recorder statistics retain accumulated sums across upgrade and daily energy reset")
    finally:
        await hass.async_stop()


if __name__ == "__main__":
    asyncio.run(main())

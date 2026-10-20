"""Check the running simulator using a disposable Home Assistant configuration."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from homeassistant import bootstrap, loader
from homeassistant.core import HomeAssistant


async def main() -> None:
    """Verify setup, refresh, reload, and options in a disposable configuration."""
    with TemporaryDirectory(prefix="kostal-simulator-check-") as directory:
        Path(directory, "custom_components").symlink_to(
            "/config/custom_components", target_is_directory=True
        )
        hass = HomeAssistant(directory)
        loader.async_setup(hass)
        try:
            initialized = await bootstrap.async_from_config_dict(
                {"homeassistant": {"name": "Simulator smoke test"}}, hass
            )
            assert initialized is not None, "Home Assistant bootstrap failed"
            from custom_components.kostal.const import SENSOR_TYPES

            result = await hass.config_entries.flow.async_init(
                "kostal", context={"source": "user"}
            )
            assert result["type"] == "form", result
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {
                    "name": "Simulated Piko",
                    "host": "http://127.0.0.1:8080",
                    "username": "pvserver",
                    "password": "simulator",
                    "monitored_conditions": list(SENSOR_TYPES),
                },
            )
            assert result["type"] == "create_entry", result
            await hass.async_block_till_done()
            states = hass.states.async_all("sensor")
            assert len(states) == len(SENSOR_TYPES), [
                (state.entity_id, state.state) for state in states
            ]
            for state in states:
                assert state.state not in ("unknown", "unavailable"), (
                    state.entity_id, state.state
                )
                print(state.entity_id, state.state)
            print(f"PASS: config flow and all {len(states)} sensor entities")
            entry = result["result"]
            instance = hass.data["kostal"][entry.entry_id]
            await instance.coordinator.async_refresh()
            assert instance.coordinator.last_update_success
            await hass.async_block_till_done()
            assert {
                state.entity_id: state.state
                for state in hass.states.async_all("sensor")
            } == {state.entity_id: state.state for state in states}
            print("PASS: coordinator refresh preserves all sensor values")

            assert await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()
            assert all(
                state.state == "unavailable"
                for state in hass.states.async_all("sensor")
            )
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            assert {
                state.entity_id: state.state
                for state in hass.states.async_all("sensor")
            } == {state.entity_id: state.state for state in states}
            print("PASS: unload and reload restore all sensor values")

            assert await hass.config_entries.async_unload(entry.entry_id)
            options = await hass.config_entries.options.async_init(entry.entry_id)
            assert options["type"] == "form", options
            selected = ["current_power", "total_energy", "daily_energy", "status"]
            options = await hass.config_entries.options.async_configure(
                options["flow_id"], {"monitored_conditions": selected}
            )
            assert options["type"] == "create_entry", options
            assert entry.options["monitored_conditions"] == selected
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            selected_states = [
                state for state in hass.states.async_all("sensor")
                if state.state != "unavailable"
            ]
            assert len(selected_states) == len(selected), [
                (state.entity_id, state.state) for state in selected_states
            ]
            expected_ids = {f"sensor.simulated_piko_{name}" for name in selected}
            assert {
                state.entity_id: state.state for state in selected_states
            } == {
                state.entity_id: state.state for state in states
                if state.entity_id in expected_ids
            }
            print("PASS: options flow and reload select four working sensors")
        finally:
            await hass.async_stop()


if __name__ == "__main__":
    asyncio.run(main())

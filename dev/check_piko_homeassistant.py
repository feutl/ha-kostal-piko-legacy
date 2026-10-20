"""Check the running simulator using a disposable Home Assistant configuration."""

import asyncio
from dataclasses import replace
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from homeassistant import bootstrap, loader
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from aiohttp import ClientSession, web
import voluptuous as vol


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
            from homeassistant.helpers.translation import async_get_translations
            labels = await async_get_translations(hass, "en", "options", {"kostal"})
            assert labels["component.kostal.options.step.init.data.poll_interval"] == (
                "Polling interval (10-300 seconds)"
            ), labels
            assert labels["component.kostal.options.step.init.data.request_timeout"] == (
                "Timeout per HTTP request (5-120 seconds)"
            ), labels
            print("PASS: installed English UI translations load through Home Assistant")
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {
                    "name": "Simulated Piko",
                    "host": "http://127.0.0.1:8080",
                    "username": "pvserver",
                    "password": "simulator",
                },
            )
            assert result["type"] == "form" and result["step_id"] == "sensors", result
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"monitored_conditions": list(SENSOR_TYPES)}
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
            registry = er.async_get(hass)
            identities = {
                entity.entity_id: entity.unique_id
                for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            }
            from custom_components.kostal.const import DOMAIN
            assert len(identities) == 20
            coordinator = entry.runtime_data
            await coordinator.async_refresh()
            assert coordinator.last_update_success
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
            assert {
                entity.entity_id: entity.unique_id
                for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            } == identities
            for sensor_type, (label, _unit, _icon) in SENSOR_TYPES.items():
                assert registry.async_get_entity_id(
                    "sensor", DOMAIN, f"SIMULATED-PIKO-0001 {label}"
                ) in identities, sensor_type
            print("PASS: original serial/label unique IDs remain unchanged")

            options = await hass.config_entries.options.async_init(entry.entry_id)
            assert options["type"] == "form", options
            selected = ["current_power", "total_energy", "daily_energy", "status"]
            for key, values in {
                "poll_interval": (9, 301, "invalid"),
                "request_timeout": (4, 121, "invalid"),
            }.items():
                for value in values:
                    try:
                        options["data_schema"]({
                            "monitored_conditions": selected, key: value,
                        })
                    except vol.Invalid:
                        pass
                    else:
                        raise AssertionError(f"{key} accepted {value!r}")
            print("PASS: polling and timeout bounds reject invalid settings")
            options = await hass.config_entries.options.async_configure(
                options["flow_id"], {
                    "monitored_conditions": selected,
                    "poll_interval": 60, "request_timeout": 20,
                }
            )
            assert options["type"] == "create_entry", options
            assert entry.options["monitored_conditions"] == selected
            await hass.async_block_till_done()
            assert entry.runtime_data is not coordinator
            assert entry.runtime_data.update_interval.total_seconds() == 60
            assert entry.runtime_data.client._timeout.total == 20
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
            print("PASS: options automatically reload four sensors and network settings")
            await check_diagnostics(hass, entry)
            await check_faults_and_isolation(hass, registry, entry, selected_states)
        finally:
            await hass.async_stop()


async def check_faults_and_isolation(hass, registry, first_entry, first_states) -> None:
    """Control a second inverter to test failures without touching the running UI."""
    mode = {"value": "normal"}
    async with ClientSession() as session:
        async def handle(request: web.Request) -> web.Response:
            """Proxy synthetic HTML with an independent serial and controlled faults."""
            if request.headers.get("Authorization") != "Basic cHZzZXJ2ZXI6c2ltdWxhdG9y":
                return web.Response(status=401)
            endpoint = "/" + request.path.rsplit("/", 1)[-1]
            if mode["value"] == "offline" and endpoint == "/index.fhtml":
                return web.Response(status=503)
            if mode["value"] == "malformed" and endpoint == "/index.fhtml":
                return web.Response(text="<html><body>Invalid</body></html>")
            if mode["value"] in ("no_ba", "single_string") and endpoint == "/BA.fhtml":
                return web.Response(status=404)
            async with session.get(
                "http://127.0.0.1:8080" + endpoint,
                headers={"Authorization": "Basic cHZzZXJ2ZXI6c2ltdWxhdG9y"},
            ) as response:
                source = (await response.text()).replace("SIMULATED-PIKO-0001", "SIMULATED-PIKO-0002")
            if mode["value"] == "wrong_device":
                source = source.replace("SIMULATED-PIKO-0002", "SIMULATED-PIKO-9999")
            if mode["value"] == "single_string" and endpoint == "/index.fhtml":
                count = 0
                def keep_first_seven(match: re.Match[str]) -> str:
                    """Remove unsupported synthetic strings/phases from this layout."""
                    nonlocal count
                    count += 1
                    return match.group() if count <= 7 else ""
                source = re.sub(
                    r'<tr><td bgcolor="#FFFFFF">.*?</td></tr>', keep_first_seven, source,
                )
            if mode["value"] == "zero_ba" and endpoint == "/BA.fhtml":
                source = re.sub(r"<b>[^<]*</b>", "<b>0W</b>", source)
            return web.Response(text=source, content_type="text/html")

        app = web.Application()
        app.router.add_get("/{page:.*}", handle)
        runner = web.AppRunner(app)
        await runner.setup()
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            host = f"http://127.0.0.1:{runner.addresses[0][1]}"
            from custom_components.kostal.const import SENSOR_TYPES
            flow = await hass.config_entries.flow.async_init(
                "kostal", context={"source": "user"}
            )
            data = {
                "name": "Second Piko", "host": host, "username": "pvserver",
                "password": "wrong",
            }
            result = await hass.config_entries.flow.async_configure(flow["flow_id"], data)
            assert result["type"] == "form" and result["errors"], result
            data["password"] = "simulator"
            result = await hass.config_entries.flow.async_configure(flow["flow_id"], data)
            assert result["type"] == "form" and result["step_id"] == "sensors", result
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"monitored_conditions": list(SENSOR_TYPES)}
            )
            assert result["type"] == "create_entry", result
            await hass.async_block_till_done()
            entry = result["result"]

            def states() -> dict[str, str]:
                """Read only entities registered to the second inverter."""
                return {
                    entity.entity_id: hass.states.get(entity.entity_id).state
                    for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
                }

            assert len(states()) == 20 and all(
                value not in ("unknown", "unavailable") for value in states().values()
            ), states()
            print("PASS: wrong credentials retry and second inverter setup")
            original_ids = {
                entity.entity_id: entity.unique_id
                for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            }

            async def reconfigure(address: str):
                """Submit a fresh reconfiguration flow for the second entry."""
                flow = await hass.config_entries.flow.async_init(
                    "kostal", context={"source": "reconfigure", "entry_id": entry.entry_id},
                )
                return await hass.config_entries.flow.async_configure(
                    flow["flow_id"], {
                        "host": address, "username": "pvserver", "password": "simulator",
                    },
                )

            rejected = await reconfigure("http://127.0.0.1:8080")
            assert rejected["type"] == "form" and rejected["errors"]["base"] == "host_exists"
            hass.config_entries.flow.async_abort(rejected["flow_id"])
            mode["value"] = "wrong_device"
            hass.config_entries.async_update_entry(entry, unique_id=None)
            rejected = await reconfigure(host + "/changed")
            assert rejected["type"] == "form" and rejected["errors"]["base"] == "wrong_device"
            assert entry.data["host"] == host
            hass.config_entries.flow.async_abort(rejected["flow_id"])
            assert await hass.config_entries.async_unload(entry.entry_id)
            assert not await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            assert entry.unique_id is None
            assert {
                entity.entity_id: entity.unique_id
                for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            } == original_ids
            mode["value"] = "normal"
            accepted = await reconfigure(host + "/changed")
            assert accepted["type"] == "abort" and accepted["reason"] == "reconfigure_successful"
            await hass.async_block_till_done()
            assert entry.data["host"] == host + "/changed"
            assert entry.unique_id == "SIMULATED-PIKO-0002"
            assert {
                entity.entity_id: entity.unique_id
                for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            } == original_ids
            print("PASS: reconfigure preserves identity/IDs and rejects another inverter or duplicate address")

            duplicate = await hass.config_entries.flow.async_init(
                "kostal", context={"source": "user"},
            )
            duplicate = await hass.config_entries.flow.async_configure(
                duplicate["flow_id"], {
                    "name": "Duplicate", "host": host + "/another-address",
                    "username": "pvserver", "password": "simulator",
                },
            )
            assert duplicate["type"] == "form" and duplicate["errors"]["base"] == "already_configured"
            hass.config_entries.flow.async_abort(duplicate["flow_id"])
            print("PASS: duplicate serial at a different address is rejected")
            for _ in range(3):
                assert await hass.config_entries.async_reload(first_entry.entry_id)
                await hass.async_block_till_done()
            for state in first_states:
                assert hass.states.get(state.entity_id).state == state.state
            assert len([
                state for state in hass.states.async_all("sensor")
                if state.state != "unavailable"
            ]) == 24
            print("PASS: repeated reloads and two-inverter isolation")

            coordinator = entry.runtime_data
            mode["value"] = "zero_ba"
            await coordinator.async_refresh()
            await hass.async_block_till_done()
            assert all(
                states()[f"sensor.second_piko_{name}"] in ("0", "0.0")
                for name in (
                    "solar_generator_power", "consumption_phase_1",
                    "consumption_phase_2", "consumption_phase_3",
                )
            ), states()
            mode["value"] = "no_ba"
            await coordinator.async_refresh()
            await hass.async_block_till_done()
            assert sum(value == "unavailable" for value in states().values()) == 4, states()
            assert states()["sensor.second_piko_current_power"] == "3600"
            print("PASS: zero BA readings and missing optional BA hardware")
            mode["value"] = "single_string"
            await coordinator.async_refresh()
            options = await hass.config_entries.options.async_init(entry.entry_id)
            choices = next(
                validator.options for key, validator in options["data_schema"].schema.items()
                if str(key) == "monitored_conditions"
            )
            assert "not detected" in choices["string3_current"]
            assert "not detected" in choices["solar_generator_power"]
            assert choices["current_power"] == "Current power"
            hass.config_entries.options.async_abort(options["flow_id"])
            await hass.async_block_till_done()
            assert states()["sensor.second_piko_current_power"] == "3600"
            assert states()["sensor.second_piko_string_3_current"] == "unavailable"
            await check_diagnostics(hass, entry)
            print("PASS: capability labels and unavailable readings for single-string/no-BA hardware")

            for failure in ("offline", "malformed"):
                mode["value"] = failure
                await coordinator.async_refresh()
                await hass.async_block_till_done()
                assert not coordinator.last_update_success
                assert set(states().values()) == {"unavailable"}, states()
                mode["value"] = "normal"
                await coordinator.async_refresh()
                await hass.async_block_till_done()
                assert coordinator.last_update_success
                assert states()["sensor.second_piko_current_power"] == "3600"
                assert all(value not in ("unknown", "unavailable") for value in states().values())
            print("PASS: HTTP outage, malformed page, unavailable states, and recovery")

            reauth = await hass.config_entries.flow.async_init(
                "kostal", context={"source": "reauth", "entry_id": entry.entry_id},
                data=entry.data,
            )
            assert reauth["type"] == "form", reauth
            invalid = await hass.config_entries.flow.async_configure(
                reauth["flow_id"], {"username": "pvserver", "password": "wrong"}
            )
            assert invalid["type"] == "form" and invalid["errors"], invalid
            valid = await hass.config_entries.flow.async_configure(
                reauth["flow_id"], {"username": "pvserver", "password": "simulator"}
            )
            assert valid["type"] == "abort" and valid["reason"] == "reauth_successful", valid
            await hass.async_block_till_done()
            assert states()["sensor.second_piko_current_power"] == "3600"
            print("PASS: reauthentication validates credentials and preserves the entry")
        finally:
            await runner.cleanup()


async def check_diagnostics(hass, entry) -> None:
    """Assert that sensitive config, identity, raw status and errors never leak."""
    from types import SimpleNamespace

    from custom_components.kostal.client import PikoError, PikoInfo
    from custom_components.kostal.diagnostics import async_get_config_entry_diagnostics

    coordinator = entry.runtime_data
    snapshot = coordinator.data
    error = coordinator.last_exception
    sentinel = "PRIVATE-IDENTITY-OR-STATUS-DO-NOT-EXPORT"
    coordinator.data = replace(
        snapshot, info=PikoInfo(sentinel, sentinel),
        values={**snapshot.values, "status": sentinel},
    )
    coordinator.last_exception = PikoError(sentinel)
    try:
        data = await async_get_config_entry_diagnostics(hass, entry)
        serialized = json.dumps(data)
        for secret in (
            sentinel, entry.data["host"], entry.data["username"],
            entry.data["password"], entry.unique_id,
        ):
            assert secret not in serialized, secret
        assert data["last_error_type"] == "PikoError"
        assert data["settings"]["selected_sensors"] == sorted(
            entry.options.get("monitored_conditions", entry.data["monitored_conditions"])
        )
        assert "detected_sensors" in data
        offline = await async_get_config_entry_diagnostics(
            hass, SimpleNamespace(data=entry.data, options=entry.options, state=entry.state),
        )
        assert offline["last_update_success"] is None
        assert offline["last_error_type"] is None
        assert offline["detected_sensors"] == []
        assert not offline["ba_readings_available"]
        print("PASS: diagnostics omit host, credentials, serial/model, raw status and error text")
    finally:
        coordinator.data = snapshot
        coordinator.last_exception = error


if __name__ == "__main__":
    asyncio.run(main())

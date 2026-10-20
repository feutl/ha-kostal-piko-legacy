# Kostal Piko Legacy - Home Assistant Integration

A Home Assistant custom component for monitoring Kostal Piko solar inverters (NOT the Plenticore models).

> **Note:** This integration is for legacy Kostal Piko inverters. If you have a Kostal Plenticore inverter, please use a different integration.

## About

This custom component integrates Kostal Piko inverters with Home Assistant, providing real-time monitoring of power generation, energy production, voltage, current, and system status.

**Based on code from:**
- https://github.com/gieljnssns/kostalpiko-sensor-homeassistant
- https://github.com/rcasula/kostalpiko-homeassistant

## Features

- **Config Flow Support**: Easy setup through the Home Assistant UI
- **Multiple Sensor Types**: Monitor various parameters of your inverter
- **BA Sensor Support**: Track consumption data when BA sensor is installed
- **Automatic Device Registration**: Creates a device entity with all sensors grouped together
- **String Monitoring**: Support for up to 3 PV strings
- **Three-Phase Monitoring**: Individual monitoring of L1, L2, and L3 phases

## Version

Current version: **1.4.0**

See [CHANGELOG.md](CHANGELOG.md) for version history and changes.

**What's New in 1.4.0:**
- ✅ Modern DataUpdateCoordinator pattern for efficient data fetching
- ✅ Automatic retry logic for communication failures
- ✅ Coordinator error handling and availability management when failures are reported
- ✅ More efficient updates - prevents duplicate fetches
- ✅ Simplified code following Home Assistant 2026 best practices
- ✅ CoordinatorEntity integration for automatic availability management

## Requirements

- Home Assistant **2026.3.0 or newer**. This is the minimum supported version
  declared in HACS; exact test results are listed below.
- Python package `kostalpiko>=0.6` (automatically installed)

## Compatibility

**Version 1.4.0 passed simulator-based testing on Home Assistant 2026.10.2**,
the latest stable release checked on October 20, 2026. No integration code
changes were needed.

The minimum supported HA version is now **2026.3.0**, replacing the historical
2021.12.0 requirement. Older HA versions are no longer supported; upgrade HA
before installing this repository update. Future HA releases still need testing.

| Home Assistant | Integration | Verification |
| --- | --- | --- |
| 2026.10.2 | 1.4.0 | Configuration validation; seven parser tests; all 20 sensors; coordinator refresh; unload/reload; options selection followed by reload; existing simulator entry restored after HA restart and checked in the browser |
| 2026.3.0 | 1.4.0 | Initial 20 sensors, refresh, and unload/reload pass; expanded options test fails because selecting four sensors still leaves 20 active readings |
| 2021.12.0 | 1.4.0 | Fails integration import: `UnitOfElectricCurrent` is absent from `homeassistant.const` |
| Other versions | 1.4.0 | Not established by these tests; the HACS minimum alone does not certify compatibility |

Tests used `kostalpiko` 0.6 and synthetic three-string, three-phase inverter
HTML, including BA readings. Real firmware variations, outage detection,
multiple inverters, and long-running energy statistics are not certified by
these results. See [DEVELOPMENT.md](DEVELOPMENT.md#remaining-verification-and-documentation-gaps)
for the remaining verification gaps.
The 2021.12.0 test stopped at the import failure, before sensor setup.

This integration works with Kostal Piko inverters that have a web interface accessible at:
```
http://pvserver:<YOUR_PASSWORD>@<YOUR_INVERTER_IP>/index.fhtml
```

Your inverter's web interface should look similar to this:

![Kostal Piko Web Interface](https://github.com/gieljnssns/kostalpiko-sensor-homeassistant/blob/master/img/Schermafbeelding%202020-03-30%20om%2011.25.18.png?raw=true)

If your web interface looks different, this integration may not work with your inverter model.

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Go to "Integrations"
3. Click the three dots in the top right corner
4. Select "Custom repositories"
5. Add this repository URL and select "Integration" as the category
6. Click "Install"
7. Restart Home Assistant

## Configuration

### UI Configuration (Recommended)

1. Go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for **Kostal Piko**
4. Enter your inverter details:
   - **Name**: A friendly name for your inverter (default: "Kostal Piko")
   - **Host**: The IP address of your inverter (format: `http://192.168.x.x`)
   - **Username**: Usually `pvserver`
   - **Password**: Your inverter's web interface password
   - **Monitored Conditions**: Select the sensors you want to track

### Changing monitored sensors

Open **Settings > Devices & Services > Kostal Piko (Legacy)**, choose
**Configure**, change the monitored conditions, and save. Then choose
**Reload** from the entry's menu to apply the selection. Automatic application
without reload has not been verified. Previously registered sensors that are
no longer selected may remain listed as unavailable.
On HA 2026.3.0, the expanded test found that previously selected sensors can
remain active even after reload; the four-sensor selection check passes on
2026.10.2.

## Available Sensors

### Basic Sensors
- **Current power** - Current power output (W)
- **Total energy** - Total energy produced (kWh)
- **Daily energy** - Energy produced today (kWh)
- **Status** - Inverter status

### String Sensors (PV Panels)
- **String 1/2/3 voltage** - DC voltage from each string (V)
- **String 1/2/3 current** - DC current from each string (A)

### Phase Sensors (AC Output)
- **L1/L2/L3 voltage** - AC voltage per phase (V)
- **L1/L2/L3 power** - AC power output per phase (W)

### BA Sensor Readings (Optional)
These sensors require a BA (Battery/consumption Analysis) sensor to be installed on your inverter:
- **Solar generator power** - Total power from solar panels (W)
- **Consumption phase 1/2/3** - Power consumption per phase (W)

## Update Frequency

The integration updates sensor values every 30 seconds to avoid overloading the inverter's web interface.

## Troubleshooting

### Cannot Connect
- Verify your inverter is accessible at `http://<YOUR_IP>/index.fhtml`
- Check that your username and password are correct
- Ensure your inverter's web interface is enabled

### BA Sensor Shows "No BA sensor installed"
Only select BA readings if the optional hardware is installed. The current
fallback also treats a valid zero BA reading as "No BA sensor installed", so
the message alone does not prove the hardware is absent. This is a known
integration limitation, not a Home Assistant 2026.10 compatibility requirement.

### Sensors Not Updating
- Check Home Assistant logs for errors
- Verify network connectivity to the inverter
- Ensure the inverter is online and producing power
- Failed requests can leave cached readings in the upstream library. An old
  numeric reading does not prove the inverter is still reachable; offline
  sensors are not guaranteed to become unavailable.

When reporting a problem, include the HA version, integration version, inverter
model/firmware, selected sensors, and redacted logs. Never post passwords,
access tokens, or a complete HA configuration/storage directory.

## Dependencies

This integration depends on the [kostalpiko](https://github.com/rcasula/kostalpiko) Python library for communicating with Kostal Piko inverters.

**Library Information:**
- **Package**: `kostalpiko` (available on [PyPI](https://pypi.org/project/kostalpiko/))
- **Source**: https://github.com/rcasula/kostalpiko
- **Maintainer**: [@rcasula](https://github.com/rcasula)
- **Functionality**: Handles HTTP communication and HTML parsing of the inverter's web interface

The library is automatically installed by Home Assistant when the integration is set up.

## Credits

This integration is based on the excellent work from:
- [@gieljnssns](https://github.com/gieljnssns) - [kostalpiko-sensor-homeassistant](https://github.com/gieljnssns/kostalpiko-sensor-homeassistant)
- [@rcasula](https://github.com/rcasula) - [kostalpiko-homeassistant](https://github.com/rcasula/kostalpiko-homeassistant)

## Development & Maintenance

### Local Home Assistant

For prerequisites, architecture, a fresh-checkout rebuild, validation, and
troubleshooting, see [DEVELOPMENT.md](DEVELOPMENT.md).

Test this integration in a separate Home Assistant Container instance with
rootless [Podman](https://podman.io/). No production Home Assistant changes,
HACS installation, privileged container, or host Python packages are needed.
This runs the custom integration, not Home Assistant OS or Supervisor add-ons.

From the repository root:

```bash
bash scripts/ha-dev.sh start
```

The first start downloads the Home Assistant **2026.10.2** image. Integration
**1.4.0** passed configuration validation, seven real-library parser tests,
all 20 sensor entities, coordinator refresh, unload/reload, and options selection
followed by reload on this version (October 20, 2026). The existing simulator
entry also worked after a full HA restart and browser check. These simulator
checks do not replace real-inverter testing.

Open http://127.0.0.1:18123, create a local test account, and complete onboarding.
Under **Settings > Devices & Services > Add Integration**, search for
**Kostal Piko (Legacy)** and enter your inverter's LAN address and credentials.
Your computer must be able to reach the real inverter, or you can use the
local simulator below without any inverter hardware or production credentials.

The repository's integration is mounted read-only into the container. After
editing the Python code, restart Home Assistant to load your changes:

```bash
bash scripts/ha-dev.sh restart
```

Useful commands:

```bash
bash scripts/ha-dev.sh logs    # Follow logs; Ctrl+C exits without stopping HA
bash scripts/ha-dev.sh check   # Validate Home Assistant configuration
bash scripts/ha-dev.sh status  # Show container status
bash scripts/ha-dev.sh stop    # Stop HA, keeping your test configuration
bash scripts/ha-dev.sh start   # Resume the existing instance
bash scripts/ha-dev.sh remove  # Remove HA and simulator containers, keeping test data
```

Test accounts, inverter credentials, history, and configuration persist in
`.local/ha/`, which Git ignores. This does not exclude that directory from
Nextcloud or other file-sync/backup tools; treat it as sensitive data.
The initial configuration is copied from
[dev/configuration.yaml](dev/configuration.yaml) only on first start. Edit
`.local/ha/configuration.yaml` for subsequent local configuration changes.
Kostal debug logging is enabled. Network discovery services are intentionally
omitted; configure the inverter by IP address. The web port is bound only to
localhost, and the container does not start automatically after a reboot.

To test a different Home Assistant version, remove the stopped container and
select an available image tag (existing test data is preserved):

```bash
bash scripts/ha-dev.sh stop
bash scripts/ha-dev.sh remove
HA_IMAGE=ghcr.io/home-assistant/home-assistant:stable bash scripts/ha-dev.sh start
```

`HA_IMAGE` applies only when creating a container. Back up `.local/ha/` before
changing versions: Home Assistant can migrate stored data, and downgrading an
existing configuration is not supported. To reset completely, stop and remove
the container, then rename `.local/ha/` before starting again.

### Testing without an inverter

Start Home Assistant first, then the synthetic legacy Piko HTTP server:

```bash
bash scripts/ha-dev.sh start
bash scripts/ha-dev.sh simulator-start
```

In the **local** Home Assistant UI at http://127.0.0.1:18123, add
**Kostal Piko (Legacy)** with:

| Field | Development value |
| --- | --- |
| Name | Simulated Piko |
| Host | `http://127.0.0.1:8080` |
| Username | `pvserver` |
| Password | `simulator` |
| Monitored conditions | Any or all sensors, including the four BA sensors |

These are fake credentials, not your production credentials. The simulator uses
the existing HA image in a separate rootless container, shares the development
HA container's network namespace, and listens only on its loopback interface.
Port 8080 is not published to your computer or LAN. No additional image or
host Python packages are required.

The simulator implements `/Solar2.fhtml`, `/index.fhtml`, and `/BA.fhtml` with
HTML matching the actual `kostalpiko` parser. This exercises HTTP authentication,
device identity, config flow, coordinator, and all 20 sensor types without
modifying the integration or replacing the library.

Edit [dev/piko-simulator.json](dev/piko-simulator.json) to change readings.
The file is reread on every request; HA normally sees changes on its next
30-second poll. Values stay fixed until edited, so they are reproducible rather
than a realistic time-varying solar model. For a nighttime example, set
`current_power` and all three `l*_power` fields to `0`, the string currents to
`0`, and `status` to `"off"`. Keep numeric fields as JSON numbers; voltage,
phase power, current power, and total energy must be integers for the legacy
parser. Keep the simulated serial number stable unless testing a new device.
Invalid fixtures produce logged HTTP 500 errors rather than fabricated success.

```bash
bash scripts/ha-dev.sh simulator-logs   # Follow HTTP requests and fixture errors
bash scripts/ha-dev.sh simulator-check  # Parser tests plus disposable HA setup test
bash scripts/ha-dev.sh simulator-stop  # Disconnect the fake inverter
bash scripts/ha-dev.sh simulator-start # Reconnect it
```

The check command installs the test requirement from
[dev/requirements-test.txt](dev/requirements-test.txt) inside the simulator
container only. It checks all parsed readings, credentials, live fixture edits,
and invalid input, then creates all 20 sensor entities in a disposable HA
configuration, checks coordinator refresh and unload/reload, and verifies an
options selection after reload. It does not add an entry to your running UI
or change its data.

`restart` also restarts an active simulator; `stop` stops both containers.
After stopping HA, run both `start` and `simulator-start` to resume simulation.
`remove` removes both containers but preserves HA test data and the fixture.
After switching HA images, recreate the simulator with `simulator-start`.

Use stopping/restarting the simulator to investigate outage handling, but note
that the upstream library can retain cached readings on failed requests.
The simulator does not guarantee that HA will show unavailable: this is behavior
to verify in the integration, not something the simulator overrides. Synthetic
HTML covers the library's expected layout, not every real firmware variation.
No raw inverter capture is needed; readings from a working HA instance can
optionally help tailor the fixture later.

Validate changes locally by adding the integration, changing monitored sensors
through its options, restarting Home Assistant, and checking sensor updates
and availability behavior when the inverter is unreachable. A passing configuration
check alone does not verify inverter communication or sensor behavior.

**Important Note:** The initial code for this integration was provided by the repositories mentioned above. All subsequent changes and updates to this codebase have been performed using vibe-coding techniques or with the assistance of AI agents. 

This approach was chosen as the maintainer is not a coder. Users should be aware of this development methodology and are encouraged to report any issues or contribute improvements through the issue tracker.

### For Maintainers

If you're creating a new release, please follow the workflow documented in [RELEASE.md](RELEASE.md) to ensure proper versioning, tagging, and GitHub release creation.

## License

See [LICENSE](LICENSE) file for details.

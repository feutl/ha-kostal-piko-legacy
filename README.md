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

Stable release: **1.4.0**. The **2.0.0-alpha.1** prerelease replaces the external
inverter package.

> **Alpha: NOT TESTED ON REAL HARDWARE.** Only synthetic inverter and automated
> Home Assistant tests have been run. Back up Home Assistant before installing;
> use this prerelease for testing, not as a certified production release.

See [CHANGELOG.md](CHANGELOG.md) for version history and changes.

**What's New in 2.0.0-alpha.1:**
- Integration-owned async inverter client; no separate pip requirements
- Python standard-library HTML parsing for five legacy string/phase layouts
- Fresh readings and explicit unavailable states after failed standard-page polls
- Correct zero BA readings; missing BA readings are unavailable, not text in watts
- Entry-local sensor setup fixes stale subscriptions and options reload behavior
- Existing configuration, device identifiers, and sensor unique IDs are preserved
- Sensor/network options reload automatically; connection changes verify the same inverter
- Configurable polling and HTTP timeouts, capability labels, and privacy-safe diagnostics

## Requirements

- Home Assistant **2026.3.0 or newer**. This is the minimum supported version
  declared in HACS; exact test results are listed below.
- No additional Python packages are installed by this integration.

## Compatibility

**Version 1.4.0 passed simulator-based testing on Home Assistant 2026.10.2**,
the latest stable release checked on October 20, 2026. No integration code
changes were needed.

**2.0.0-alpha.1** passes the packaged-integration test suite on **2026.3.0**
and **2026.10.2**, in fresh HA containers without `kostalpiko` installed:
19 parser/HTTP tests plus HA config flow, all 20 sensors, identity preservation,
refresh, automatic options reload, connection reconfiguration, redacted diagnostics,
two-inverter isolation, zero/missing BA, HTTP outage and malformed-page recovery,
and reauthentication. Separate-process 1.4.0-to-alpha upgrade tests preserve
registry customizations and replay recorder daily-reset/hourly statistics.
Real-device firmware
testing is still required before publishing a stable release.

The minimum supported HA version is now **2026.3.0**, replacing the historical
2021.12.0 requirement. Older HA versions are no longer supported; upgrade HA
before installing this repository update. Future HA releases still need testing.

| Home Assistant | Integration | Verification |
| --- | --- | --- |
| 2026.10.2 | 1.4.0 | Configuration validation; seven parser tests; all 20 sensors; coordinator refresh; unload/reload; options selection followed by reload; existing simulator entry restored after HA restart and checked in the browser |
| 2026.3.0 | 1.4.0 | Initial 20 sensors, refresh, and unload/reload pass; expanded options test fails because selecting four sensors still leaves 20 active readings |
| 2021.12.0 | 1.4.0 | Fails integration import: `UnitOfElectricCurrent` is absent from `homeassistant.const` |
| Other versions | 1.4.0 | Not established by these tests; the HACS minimum alone does not certify compatibility |

The 1.4.0 tests used `kostalpiko` 0.6 and synthetic three-string, three-phase inverter
HTML, including BA readings. Those historical checks did not certify outage
detection or multiple inverters; the alpha adds synthetic regression coverage
for both. Real firmware variations and long-running energy statistics remain
unverified. See [DEVELOPMENT.md](DEVELOPMENT.md#remaining-verification-and-documentation-gaps)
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

For **2.0.0-alpha.1**, enable **Show beta versions** in HACS's download/version
dialog (the name also covers alpha prereleases), select **2.0.0-alpha.1**, download,
and restart HA. If it is not offered, use the manual release ZIP below.
The actual HACS installation/update path has not yet been verified.

### Manual alpha package

Back up HA first. Download the ZIP and checksum from the
[v2.0.0-alpha.1 release](https://github.com/feutl/ha-kostal-piko-legacy/releases/tag/v2.0.0-alpha.1).
Extract `kostal-2.0.0-alpha.1.zip` into
`<config>/custom_components/`, producing `custom_components/kostal/manifest.json`.
Replace the old `kostal` directory rather than nesting the new directory inside
it, then restart HA. Existing entries and sensor IDs are retained; do not delete
and recreate the integration. The old `kostalpiko` package may remain installed
but is no longer imported or needed; do not manually uninstall shared packages
from a production HA environment.

The alpha has **not been tested on real hardware**. Hardware validation is required
before a stable release. Keep a
backup of the old integration directory if you need to roll back. Legacy entries
adopt their existing inverter serial as the config-entry identifier; entity and
device identifiers and the config-entry version remain unchanged.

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
   - **Polling interval**: 30 seconds by default (10-300 seconds)
   - **Timeout per HTTP request**: 15 seconds by default (5-120 seconds)
5. After connection validation, select the sensors you want to track.
   Sensors not found on the current pages are marked **not detected; unavailable**.
   This is not a permanent hardware inventory: keep optional sensors selected
   if their hardware is only temporarily unavailable.

### Changing monitored sensors

Open **Settings > Devices & Services > Kostal Piko (Legacy)**, choose
**Configure**, change the monitored conditions or network settings, and save.
The integration reloads automatically; no separate reload is required.
Previously registered sensors that are
no longer selected may remain listed as unavailable.
The 1.4.0 options-selection failure on HA 2026.3.0 is fixed in 2.0.0-alpha.1;
the four-sensor selection check now passes on both tested HA versions.

### Changing the inverter address or credentials

Choose **Reconfigure** in the integration entry's menu. Enter the new address
and credentials for the **same inverter**. Its serial must match the existing
device; a different inverter or duplicate address/serial is rejected. Existing
entity IDs, custom names, selected sensors, and network options are retained.
Rejected credentials during polling also offer HA's reauthentication flow.

### Downloading diagnostics

Use **Download diagnostics** in the integration entry's menu. The export
contains version, settings, selected/detected sensor keys, availability, and
the error class only. It excludes host addresses, credentials, serial/model,
raw status, readings, HTML, and exception messages. Review any downloaded file
before sharing; HA may add its own general system metadata.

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

The integration polls every **30 seconds** by default. Configure **10-300 seconds**
through the options flow; avoid unnecessarily frequent requests to old hardware.
The timeout applies to **each HTTP request**, not the entire multi-page refresh.
HA may back off after failures; a slow refresh can exceed the configured interval,
but coordinator updates do not overlap.

## Troubleshooting

### Cannot Connect
- Verify your inverter is accessible at `http://<YOUR_IP>/index.fhtml`
- Check that your username and password are correct
- Ensure your inverter's web interface is enabled

### BA Sensors Unavailable
Only select BA readings if the optional hardware is installed. In 2.0.0-alpha.1,
a missing BA page or malformed BA data makes only the BA sensors unavailable;
valid zero readings stay numeric zero. A non-404 BA request or parsing failure
is logged. Authentication rejection on any page triggers reauthentication.
Version 1.4.0's "No BA sensor installed" fallback incorrectly treated zero as
missing; that fallback has been removed.

### Sensors Not Updating
- Check Home Assistant logs for errors
- Verify network connectivity to the inverter
- Ensure the inverter is online and producing power
- In 2.0.0-alpha.1, failed or malformed standard-page polls make sensors
  unavailable; fresh data restores them on a subsequent successful poll.
- Requests time out after 15 seconds per page. The client does not follow
  redirects; configure the inverter's direct URL.
- If HA requests reauthentication, enter the inverter's current credentials.

When reporting a problem, include the HA version, integration version, inverter
model/firmware, selected sensors, and redacted logs. Never post passwords,
access tokens, or a complete HA configuration/storage directory.

## Dependencies

Starting with 2.0.0-alpha.1, the inverter client and HTML parser are maintained
in this repository. The manifest has an empty `requirements` list: it no longer
downloads `kostalpiko` or adds a direct dependency on `requests` or `lxml`.

The integration still runs inside Home Assistant and uses HA-provided
`aiohttp` and `voluptuous`, plus the Python standard library. It is not
independent of Home Assistant's APIs or runtime, but it no longer relies on a
separately maintained inverter package remaining available on PyPI.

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

The first start downloads the Home Assistant **2026.10.2** image. Run
`bash scripts/ha-dev.sh simulator-check` for dependency-free client and HA
lifecycle tests. See [DEVELOPMENT.md](DEVELOPMENT.md) for the two-version ZIP
test matrix. Simulator checks do not replace real-inverter testing.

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
HTML matching the legacy inverter page contract. This exercises HTTP authentication,
device identity, config flow, coordinator, and all 20 sensor types without
modifying the integration to enable testing.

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

The check command installs no packages. It tests the owned parser and HTTP
client, then creates all 20 sensor entities in a disposable HA configuration.
It also checks identity preservation, options/reloads, two-inverter isolation,
BA edge cases, failure/recovery, and reauthentication. It does not add an entry
to your running UI or change its data.

`restart` also restarts an active simulator; `stop` stops both containers.
After stopping HA, run both `start` and `simulator-start` to resume simulation.
`remove` removes both containers but preserves HA test data and the fixture.
After switching HA images, recreate the simulator with `simulator-start`.

Use stopping/restarting the simulator to investigate outage handling. The owned
client raises on failed standard-page polls rather than reusing cached readings.
Synthetic
HTML covers the known legacy layouts, not every real firmware variation.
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

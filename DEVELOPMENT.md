# Rebuilding the local Home Assistant test environment

This guide describes the hardware-free development setup introduced on
October 20, 2026. It runs the real Kostal integration and its owned HTTP
client against a synthetic inverter, without installing anything on a
production Home Assistant instance.

This repository contains a **custom integration**, not a Supervisor add-on.
Home Assistant Container is sufficient for testing it; Home Assistant OS,
Supervisor, HACS, and inverter hardware are not required.

## 1. Prerequisites

- A Linux machine with Bash, Git, and a working **rootless Podman** installation.
  Install Podman using your distribution's instructions, including its rootless
  networking and user-namespace prerequisites.
- Internet access for HA images and optional developer/legacy-upgrade test tools.
  The current integration and its parser/HA smoke tests require no pip installs.
- Enough disk space for the HA image and local configuration/history.
- Local TCP port **18123** available for the browser interface.
- A checkout of this repository containing the development files listed below.

Run all commands below as your normal user from the repository root. Do not
use `sudo`: rootful and rootless Podman have separate container storage.
The helper explicitly uses Podman; having Docker installed is not a substitute.
No Podman API socket, Compose service, host Python environment, or host Python
packages are needed.

### 2.0 release and validation

The maintainer reports that 2.0.0-alpha.1 ran without problems for several
weeks on one physical inverter. Model, firmware, HA version and BA presence
were not recorded. Other hardware configurations remain unverified.

Integration **2.0.0** has no pip requirements. The alpha ZIP was tested in clean
HA **2026.3.0** and **2026.10.2** containers with `kostalpiko` explicitly
confirmed absent. The suite covers 19 parser/HTTP tests and HA config flow,
20 sensors, original unique IDs, refresh, automatic options reload, settings bounds,
same-device reconfiguration, diagnostics privacy, repeated reloads, two-inverter
isolation, zero/missing BA, HTTP/malformed-page recovery, and reauthentication.
The current integration is extracted from the ZIP, not source-mounted.
The persistent development instance was also rebuilt from the clean HA
2026.10.2 image with this prerelease and no `kostalpiko` installed. Its existing
device ID and 20 entities survived the restart; the browser showed
the self-contained prerelease, 3600 W current power, and 12.5 kWh daily energy.
Stopping the real simulator and waiting through normal polling made all 20
browser readings unavailable; restarting it restored the readings on a
subsequent scheduled poll without reloading the integration.
After the configuration/diagnostics changes, the browser showed
the prerelease version, the same device and 20 entities. The options form displayed
translated sensor/network labels and automatic-reload guidance; submitting the
unchanged settings succeeded and automatically reloaded the entry. English
translations are now shipped explicitly, rather than relying on strings.json.

### Historical 1.4.0 evidence

Integration **1.4.0** was verified with Home Assistant **2026.10.2** and
`kostalpiko` **0.6** on October 20, 2026, after upgrading the local instance
from 2026.3.0. Configuration validation, all seven parser tests, creation of
all 20 sensors, coordinator refresh, unload/reload, and options selection
followed by reload passed without integration source changes.
The existing simulator entry also survived a full HA process restart; the
browser showed version 1.4.0, one device, 20 entities, and readings including
3600 W current power and 12.5 kWh daily energy afterward.
The HA image tag is pinned by default. The 2.0 client replaces that external
library with `custom_components/kostal/client.py`, using HA's `aiohttp` session
and the standard-library HTML parser.

## 2. Architecture and isolation

```text
Host browser
    |
    | http://127.0.0.1:18123
    v
ha-kostal-dev container :8123
    |
    | Kostal integration -> owned async HTTP client -> HTTP Basic authentication
    | http://127.0.0.1:8080
    v
piko-kostal-dev container :8080
    |
    +-- synthetic HTML generated from dev/piko-simulator.json
```

The simulator joins the HA container's **network namespace**. That is why
`127.0.0.1:8080` inside HA reaches the simulator, even though it is a separate
container. That address is not a simulator endpoint for the host browser.
Only HA's port 8123 is published, as host loopback port 18123. The simulator
port is not published to the host or LAN.

| Resource | Purpose |
| --- | --- |
| `ha-kostal-dev` | Real HA runtime; source is mounted, not installed through HACS |
| `piko-kostal-dev` | Separate simulator process using the same local HA image |
| `custom_components/` | Mounted read-only at `/config/custom_components` in HA |
| `.local/ha/` | Writable HA configuration, accounts, credentials, and database |
| `dev/` | Mounted read-only at `/simulator` in the simulator container |

Both containers are rootless and require no privileged mode or host networking.
On SELinux systems, the helper uses `:Z` for private configuration and `:z` for
shared source mounts. Use a dedicated checkout rather than a production
configuration directory.

## 3. Build the environment from a fresh checkout

Obtain the source and enter the repository:

```bash
git clone https://github.com/feutl/ha-kostal-piko-legacy.git
cd ha-kostal-piko-legacy
```

Start HA, then start the simulator:

```bash
bash scripts/ha-dev.sh start
bash scripts/ha-dev.sh simulator-start
bash scripts/ha-dev.sh status
```

The first command downloads the HA image if needed and copies
[dev/configuration.yaml](dev/configuration.yaml) to
`.local/ha/configuration.yaml` **only if that file does not exist**.
Initial startup can take a minute.

Open **http://127.0.0.1:18123**, create a local test account, and complete HA
onboarding. These accounts and settings are independent of production.

Under **Settings > Devices & Services > Add Integration**, search for
**Kostal Piko (Legacy)** and use:

| Field | Value |
| --- | --- |
| Name | `Simulated Piko` |
| Host | `http://127.0.0.1:8080` |
| Username | `pvserver` |
| Password | `simulator` |
| Monitored conditions | All 20 sensors, or a subset you want to test |

The credentials are development-only Basic authentication credentials embedded
in the simulator setup. Do not enter your production credentials.

Expect a simulated PIKO device with values such as 3600 W current power,
12.5 kWh daily energy, three PV strings, three AC phases, and four BA readings.
The automated checks below do not create this entry in the running UI; adding
it manually is still required for interactive testing.

## 4. Why simulate the HTTP interface?

Rather than mocking integration objects, the simulator serves the three pages
the integration-owned client requests:

| Path | Parser contract reproduced |
| --- | --- |
| `/Solar2.fhtml` | Serial number and model in positional table cells |
| `/index.fhtml` | 15 numeric cells with `bgcolor="#FFFFFF"` plus a status cell |
| `/BA.fhtml` | Ordered `<b>` elements containing numeric readings with a trailing unit |

For the standard page, 15 measurements plus status select the
three-string/three-phase layout. The status is placed at the expected
second-table, eighth-row, third-cell location. For BA data, generator power is
at index 5 and phase consumption at indices 8, 9, and 10.

These deliberately minimal HTML pages reproduce the parser contract, not the
visual appearance of an inverter web interface. Requests with incorrect
credentials return HTTP 401; unknown paths return 404; invalid fixture data
is logged and returns 500.

This exercises the real path:

```text
HA config flow -> HTTP validation -> config entry -> coordinator polling
    -> owned HTML parsing -> device registration -> sensor entities
```

No production integration code is modified to enable simulation.

## 5. Everyday edit-and-test workflow

### Change integration code

Edit files in [custom_components/kostal/](custom_components/kostal/), then:

```bash
bash scripts/ha-dev.sh restart
```

The read-only bind mount exposes source changes immediately, but HA must restart
to reload Python modules. An active simulator is stopped before HA restarts and
started again afterward.

For HA configuration changes, edit `.local/ha/configuration.yaml`, not the
initial template. The small development configuration enables the UI, history,
configuration management, and Kostal debug logging. Network discovery is omitted
because the inverter is configured by an explicit address.

### Change simulated readings

Edit [dev/piko-simulator.json](dev/piko-simulator.json) and save it. Every HTTP
request rereads the fixture; HA normally sees changes at its next 30-second poll.
There is no automatic solar production curve or energy accumulation.

Fixture rules:

- Keep `serial`, `model`, and `status` as nonempty strings.
- Keep measurement values as finite, nonnegative JSON numbers, not strings.
- Use integers for voltages, phase powers, current power, and total energy.
  Daily energy and string currents may be fractional.
- Keep all required fields, even if you monitor only a subset of sensors.
- Keep the serial stable unless intentionally testing a different device.
  HA uses it to identify the device and sensors.

For nighttime, set current power, all three AC phase powers, and string currents
to zero, and set status to `"off"`. Adjust other fields as appropriate for your
scenario; the simulator does not enforce electrical consistency between values.
Zero BA readings are supported and covered by the client tests. Missing BA
hardware is simulated by the controlled HTTP server in the HA smoke test.

You do not need raw inverter data. Optionally use non-sensitive sensor readings
from a working HA instance to tailor the fixture. Do not copy production account
data, credentials, or device identifiers into a shared fixture.

## 6. Validation

With both containers running:

```bash
bash scripts/ha-dev.sh check
bash scripts/ha-dev.sh simulator-check
```

`check` validates HA configuration; it does not prove that sensors work.

`simulator-check` performs two independent checks:

1. Runs [dev/test_piko_client.py](dev/test_piko_client.py) inside HA with no
   package installation. The 19 standard-library unittest cases cover five
   layouts, identity, nested/optional tags, zero/placeholder readings, BA data,
   malformed input, real HTTP auth, redirects/status errors, timeouts, oversized
   pages, excessive nesting, live changes, connection loss, and recovery.
2. Runs [dev/check_piko_homeassistant.py](dev/check_piko_homeassistant.py) inside
   HA with a temporary configuration directory. It completes the config flow
   against the running simulator, creates all 20 sensor entities, and asserts
   that none are `unknown` or `unavailable`. It also verifies original unique
   IDs, coordinator refresh, unload/reload, and selecting four sensors through
   options with automatic reload. A controlled second inverter tests wrong
   credentials, repeated reloads, isolation, zero/missing BA, HTTP outage and
   malformed-page unavailability/recovery, reauthentication, same-serial connection
   changes, duplicate serial rejection, and missing-capability labels. Settings
   bounds and diagnostics privacy are also asserted.
   Unselected registered entities can
   remain as `unavailable` placeholders in HA. The temporary configuration is
   cleaned up; the running UI's entries and database are not changed.

Expected results are 19 passing unit tests and messages including:

```text
PASS: config flow and all 20 sensor entities
PASS: coordinator refresh preserves all sensor values
PASS: unload and reload restore all sensor values
PASS: options automatically reload four sensors and network settings
```

Also test manually in the UI: changing selected sensors/network settings,
reconfiguring the connection, downloading diagnostics, restarting HA, and
observing updated fixture values. The package suite below additionally tests
a full process restart with persisted entries.
HA's usual warning that a custom integration is untested by Home Assistant is
expected and is not a simulator failure.

### Outage tests and limitations

```bash
bash scripts/ha-dev.sh simulator-stop
# Observe HA after one or more polling intervals.
bash scripts/ha-dev.sh simulator-start
```

The owned client raises on standard-page communication or parsing
failures. The coordinator marks readings unavailable until a successful poll.
Each page has a 15-second default total timeout (configurable from 5-120 seconds).
A missing BA page (404 or a page without
BA measurements) makes only BA sensors unavailable; other BA HTTP/parsing
failures are logged. HTTP 401/403 on any page requests reauthentication.
This intentionally changes 1.4.0's cached-reading behavior.

This setup does not certify real firmware HTML variations, network timing,
physical BA hardware behavior, other inverter layouts, or long-running energy
statistics. Further real-device testing remains useful.

### Remaining verification and documentation gaps

Older-version checks on October 20, 2026 used disposable containers without
downgrading the persistent 2026.10.2 configuration. These results concern
**1.4.0**, not the 2.0 client:

- **HA 2021.12.0 / kostalpiko 0.6:** importing the unchanged integration fails
  with `ImportError: cannot import name 'UnitOfElectricCurrent' from
  'homeassistant.const'`. This is an integration load blocker, not a smoke-test
  harness failure. Sensor setup was not reached.
- **HA 2026.3.0 / kostalpiko 0.6:** the expanded HA smoke test passes initial
  creation of all 20 sensors, coordinator refresh, and unload/reload. The final
  options assertion fails: selecting four sensors and setting up the entry
  again leaves all 20 readings active. This is not a full compatibility pass.
- **HA 2026.10.2 / kostalpiko 0.6:** all documented checks pass.

These are remaining items; they do not invalidate the passing 2026.10.2 checks:

| Item | Current evidence / next step |
| --- | --- |
| Minimum supported HA version (resolved) | HACS requires 2026.3.0. The 2.0 alpha passed on 2026.3.0 and 2026.10.2, including options selection. HA releases before 2026.3.0 are unsupported. |
| Real inverter | The maintainer reports several weeks without problems on one inverter with the alpha; model, firmware, HA version and BA presence are not recorded. Further configurations need testing; do not publish credentials or serial numbers. |
| Offline and recovery behavior | Alpha tests cover stopped HTTP server, status errors, timeout, malformed pages, HA unavailable/recovery, and credential reauthentication. Physical-network behavior still needs hardware validation. |
| Zero / missing BA readings (resolved) | Numeric zeros and absent BA are asserted at the parser, HTTP client, and HA entity levels. |
| Options application (resolved) | Saving selections and network settings reloads automatically on both supported test versions; no manual reload/update listener is used. |
| Connection and diagnostics (resolved locally) | Same-serial changes, legacy/offline identity guards, duplicate rejection, and allowlisted diagnostic privacy pass automated tests. |
| Lifecycle isolation (resolved) | Repeated reloads and two independent inverter entries pass; no global dispatcher remains. |
| Live polling | Explicit refresh is automated. Actual scheduled polling was manually verified by stopping/restarting the simulator and observing all 20 browser sensors become unavailable and recover. Timed fixture edits are not asserted by the automated HA smoke test. |
| Energy statistics | Actual HA recorder compiles deterministic history replays across a persisted 1.4.0-to-alpha upgrade, asserting daily resets, preserved sums, and hourly results. Long-running physical production and Energy dashboard UI remain unverified. |
| Installation path | ZIP extraction and tests pass in clean HA containers without source mounts or kostalpiko. Fresh HACS installation/update remains unverified. |
| Continuous integration (deferred) | Local checks only, intentionally deferred by the maintainer; no workflow added. |
| Process restart (resolved locally) | Separate legacy/current processes share temporary storage and recorder DB; entry/device/entity IDs, custom names/IDs and disabled selections are asserted. |

### Build and test the installable ZIP

The packager needs only Python 3.14+ (no HA installation or third-party
packages). Run it using your selected interpreter:
The example assumes `.venv/bin/python` already exists; substitute your installed
Python 3.14+ executable if using a different environment.

```bash
.venv/bin/python scripts/package-integration.py
bash scripts/test-package.sh .local/dist/kostal-2.0.0.zip
```

The first command creates a ZIP and SHA256 sidecar in Git-ignored
`.local/dist/`. It validates matching manifest/code versions and an empty
requirements list; only integration source/JSON files and the repository
license and English UI translations are included. The packager requires matching
English translation/source strings. No credentials, test data, caches, or HA storage are
packaged. Extract the ZIP into HA's `custom_components/` directory.

The second command requires the development HA and simulator running. It
starts disposable HA 2026.3.0 and 2026.10.2 containers sharing the simulator
network, extracts the actual ZIP to temporary configuration, asserts
`kostalpiko` is absent, compiles the source, and runs the unit and HA suites.
The current-version tests run without pip installs. The additional upgrade test
extracts actual 1.4.0 source from commit `0352657`, installing its historical
`kostalpiko==0.6` requirement into a separate test-only target. It starts legacy
and current HA processes in sequence against the same temporary storage and database;
the current process does not include that target on its import path. The legacy
phase therefore still needs PyPI access and the old wheel; current operation does
not. These containers are removed after testing and do not modify the running
HA configuration.

The upgrade test uses the real integration, registries, recorder database and
HA statistics engine. To avoid waiting for clock windows, it replays controlled
historical state sequences at the sensor history query boundary. This verifies
daily reset arithmetic and accumulated five-minute/hourly sums across the restart,
not multi-day wall-clock behavior or the Energy dashboard frontend.

### Local lint and type checks (no CI)

```bash
bash scripts/check-code.sh
```

This disposable HA 2026.3.0 container installs pinned developer-only Ruff and
Pyright from [dev/requirements-dev.txt](dev/requirements-dev.txt), checks runtime
integration imports/formatting and basic typing, and is then removed. Pyright uses
HA's real source at `/usr/src/homeassistant` because editable-install import hooks
are not understood by its static resolver. No missing-import errors are suppressed.
Pyright also downloads a Node runtime if the image does not provide one.
No developer tools or requirements are shipped in the integration ZIP.

A production HA upgrade should always start with a backup; retain the previous
integration directory for rollback.

## 7. Lifecycle and rebuilding

| Command following `bash scripts/ha-dev.sh` | Effect |
| --- | --- |
| `start` | Create/start HA; does not start a stopped simulator |
| `simulator-start` | Create/start the simulator after HA is running |
| `status` | Show both containers |
| `logs` | Follow HA logs; Ctrl+C only stops following |
| `simulator-logs` | Follow simulator requests and errors |
| `restart` | Restart HA and an already-active simulator |
| `stop` | Stop the simulator if running, then HA; keep all test data |
| `simulator-stop` | Stop only the simulator |
| `remove` | Remove both containers; keep configuration and fixture files |

There is no automatic boot startup. To resume after a reboot or `stop`:

```bash
bash scripts/ha-dev.sh start
bash scripts/ha-dev.sh simulator-start
```

To rebuild containers while retaining accounts, entries, and history:

```bash
bash scripts/ha-dev.sh stop
bash scripts/ha-dev.sh remove
bash scripts/ha-dev.sh start
bash scripts/ha-dev.sh simulator-start
bash scripts/ha-dev.sh simulator-check
```

Run lifecycle commands only after creating HA. If HA creation failed, use
`status` and resolve that failure before proceeding.

### Test another HA version

Back up `.local/ha/` first, or use a fresh test configuration. Stop and remove
both containers, then select an available HA image tag:

```bash
bash scripts/ha-dev.sh stop
bash scripts/ha-dev.sh remove
HA_IMAGE=ghcr.io/home-assistant/home-assistant:stable bash scripts/ha-dev.sh start
bash scripts/ha-dev.sh simulator-start
bash scripts/ha-dev.sh simulator-check
```

`HA_IMAGE` is only read when creating HA. The simulator reuses that container's
local image ID. Prefer an explicit release tag for repeatable testing; `stable`
changes over time. Do not downgrade a configuration migrated by a newer HA.

### Start with completely fresh HA data

Stop and remove the containers, then **rename** `.local/ha/` to a uniquely named
backup directory before starting again. Do not delete production data or reuse
a production configuration. The helper creates a new `.local/ha/` automatically;
you will repeat onboarding and add the simulated integration again.

The fixture remains in the checkout. Save a copy if you want to preserve custom
readings before changing them.

## 8. Troubleshooting

| Symptom | What to check |
| --- | --- |
| `podman: command not found` or rootless startup errors | Install/configure rootless Podman using distribution documentation; Docker alone will not run this helper |
| Image download fails | Internet/registry access and whether the requested image tag exists |
| HA browser page does not open | Allow startup time, check `status` and `logs`, and check for a conflict on host port 18123 |
| Integration is absent from Add Integration | Finish onboarding, restart HA, refresh the browser, and inspect HA logs for custom component loading errors |
| Simulator connection fails | Start HA first, then `simulator-start`; use `http://127.0.0.1:8080` inside HA, not host port 18123 or a production address |
| HTTP 401 | Use exactly `pvserver` / `simulator` |
| HTTP 500 or readings stop changing | Inspect `simulator-logs` for invalid JSON, missing fields, or invalid numeric types |
| Changes do not appear | Allow 30 seconds for readings; restart HA for integration code; restart the simulator after changing simulator Python code |
| Smoke check fails after dependency updates | Inspect parser errors and compare the installed library contract with the three simulated page layouts |
| Container name already exists or setup moved directories | Use the helper's `status`; existing containers keep their original mounts, so stop/remove/recreate them from the intended checkout |

## 9. Data safety and files needed for reconstruction

`.local/ha/` is Git-ignored but may still be copied by Nextcloud, backups, or
other sync tools. Treat it as sensitive: it contains local HA accounts and may
contain real inverter credentials if you tested hardware. Keep it out of
published archives and shared repositories.

Keep these source files together when reproducing or maintaining the setup:

- [scripts/ha-dev.sh](scripts/ha-dev.sh): container lifecycle and validation.
- [dev/configuration.yaml](dev/configuration.yaml): first-start HA template.
- [dev/piko_simulator.py](dev/piko_simulator.py): HTTP server and synthetic HTML.
- [dev/piko-simulator.json](dev/piko-simulator.json): editable synthetic readings.
- [dev/test_piko_client.py](dev/test_piko_client.py): owned parser and HTTP tests.
- [dev/check_piko_homeassistant.py](dev/check_piko_homeassistant.py): disposable
  HA config-flow and entity smoke check.
- [scripts/package-integration.py](scripts/package-integration.py): ZIP and checksum builder.
- [scripts/test-package.sh](scripts/test-package.sh): clean-container two-version package tests.
- [dev/check_upgrade.py](dev/check_upgrade.py): persisted legacy upgrade and statistics replay.
- [scripts/check-code.sh](scripts/check-code.sh), [pyproject.toml](pyproject.toml),
  and [dev/requirements-dev.txt](dev/requirements-dev.txt): local lint/type tooling.
- [custom_components/kostal/](custom_components/kostal/): integration under test.
- [.gitignore](.gitignore): excludes local HA data, package artifacts, and Python caches.

The containers are disposable; source files plus these instructions are enough
to recreate the environment. Existing test accounts/history require a separate,
private backup of `.local/ha/`.

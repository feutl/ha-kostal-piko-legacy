# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-12-09

### Changed
- Promoted the self-contained client from 2.0.0-alpha.1 to a stable release.
  See the alpha notes below for the changes from 1.4.0, including the minimum
  Home Assistant version of 2026.3.0 and upgrade considerations.
- The maintainer reports several weeks of trouble-free operation of the alpha
  on one physical inverter. Model, firmware, HA version and BA configuration
  were not recorded; other hardware and firmware remain unverified.

## [2.0.0-alpha.1] - 2026-10-20

> At the October 20 alpha release, verification used synthetic inverter responses
> and local HA containers only. Subsequent physical-inverter feedback is recorded
> under 2.0.0 above.

### Changed
- Replaced `kostalpiko` with an integration-owned async HTTP client and Python
  standard-library HTML parser; the manifest now has no pip requirements
- Preserved all five known string/phase layouts, config entry data, serial-based
  device identifiers, sensor names, and sensor unique IDs
- Removed the unused `PikoHolder`, blocking requests, and global dispatcher setup;
  sensor setup is now awaited and entry-local
- Fixed the HA 2026.3.0 options/reload regression and cross-entry subscription risk
- Standard-page request/parsing failures now make sensors unavailable and recover
  on fresh readings; requests have timeouts, response limits, and no redirects
- Fixed zero BA readings; missing or failed optional BA data no longer emits
  strings in watt sensors or retains cached optional values
- Added credential reauthentication, 19 parser/HTTP tests, expanded HA fault and
  lifecycle tests, a ZIP/checksum builder, and clean-container package matrix
- Packaged alpha tested on HA 2026.3.0 and 2026.10.2 without `kostalpiko`
  installed; physical-inverter validation had not yet been reported at that time
- Existing development entry upgraded from 1.4.0 to the prerelease and checked in the
  browser after restart: same device ID, 20 entities, and expected readings
- Real simulator stop/start verified unavailable and recovery states through
  the running instance's scheduled polling, without an integration reload
- Added automatic options reload and configurable polling (10-300 seconds,
  default 30) and per-request timeout (5-120 seconds, default 15)
- Added serial-safe connection reconfiguration and duplicate-device protection,
  including offline legacy identity recovery from the device registry
- Split setup into connection validation and capability-annotated sensor selection;
  missing readings remain selectable for temporarily offline optional hardware
- Added allowlisted diagnostics excluding addresses, credentials, device identity,
  readings, raw pages, and exception messages
- Added separate-process 1.4.0-to-alpha upgrade regression tests for entry/device/
  entity identity, custom names/IDs, disabled entities, recorder sum continuity,
  daily energy reset, and hourly statistics
- Added pinned local Ruff/Pyright checks against real HA 2026.3.0 types;
  CI remains explicitly deferred
- Added packaged English custom-integration translations, parity validation with
  strings.json and HA translation-loading regression checks; browser validation
  exposed raw setting keys when only strings.json was present

### Added
- Isolated rootless Podman development instance using Home Assistant 2026.10.2
- Local start, stop, restart, logs, status, configuration-check, and removal commands
- Read-only integration mount and Git-ignored persistent test configuration
- Local testing instructions, version switching, and test-data safety notes
- Hardware-free Piko HTTP simulator with editable synthetic readings for all 20 sensors
- Simulator lifecycle commands, real-library parser tests, and a disposable HA entity smoke test
- Rebuild guide covering local environment prerequisites, simulator architecture,
  validation, lifecycle, troubleshooting, and test-data safety
- Automated HA coordinator refresh, unload/reload, and options-selection checks

### Changed
- **BREAKING (support policy):** Raised the minimum Home Assistant version in
  HACS from 2021.12.0 to 2026.3.0. Older HA versions
  are no longer supported; upgrade HA before installing this repository update.
  The known 2026.3.0 options-selection limitation remains documented;
  2026.10.2 is the latest tested version and passes the expanded suite.
- Upgraded the local HA test baseline from 2026.3.0 to 2026.10.2; integration
  1.4.0 passed configuration validation, seven parser tests, all 20 sensor
  entities, refresh, reload, and options selection without integration code changes
- Documented the full HA restart/browser check, exact compatibility evidence,
  options reload instructions, and remaining verification gaps
- Corrected unsupported offline-detection claims and obsolete roadmap status;
  documented the historical HACS minimum separately from tested versions
- Tested older HA versions in disposable containers: 2021.12.0 fails integration
  import (missing `UnitOfElectricCurrent`); 2026.3.0 passes setup, refresh, and
  reload but fails the four-sensor options selection assertion
- Added a compatibility-only publishing checklist and version-aware,
  privacy-conscious bug reporting guidance

## [1.4.0] - 2026-04-09

### Added
- Implemented modern DataUpdateCoordinator pattern for efficient data fetching
- Automatic retry logic for failed inverter communication
- Better error handling with UpdateFailed exceptions
- Comprehensive error handling for sensor updates
- Sensors now properly show "unavailable" when inverter is offline

### Changed
- **BREAKING**: Major refactoring to use DataUpdateCoordinator pattern
- PikoSensor now extends CoordinatorEntity for automatic updates
- Removed manual async_update() and _update() methods from sensors
- Using raw Piko class from library instead of PikoHolder wrapper
- State property now computes directly from coordinator data
- More efficient updates - coordinator prevents duplicate fetches
- Coordinator initialization moved to setup phase (fixes ConfigEntryError)

### Improved
- Better logging of errors with exception details
- Simplified sensor code following modern HA 2026 patterns
- Automatic update scheduling via coordinator (30-second intervals)
- Graceful recovery when inverter comes back online
- Cleaner async code structure

### Fixed
- Fixed ConfigEntryError during integration setup
- Fixed timing issue with coordinator first refresh
- Better handling of missing ba_data attribute (for inverters without BA sensor)
- Proper availability handling through CoordinatorEntity

### Technical Details
- Coordinator manages all data fetching and error handling
- First refresh happens during SETUP_IN_PROGRESS state (not LOADED)
- CoordinatorEntity automatically handles sensor availability
- UpdateFailed exceptions properly propagated for retry logic

## [1.3.1] - 2026-03-09

### Fixed
- Options flow compatibility for Home Assistant 2026.3.0
- Deprecated `hass.loop.create_task()` replaced with `asyncio.create_task()`
- Deprecated `hass.add_job()` replaced with `hass.async_create_task()`
- Removed deprecated `@Throttle` decorator from sensor updates
- Removed deprecated `CONNECTION_CLASS` from config flow

### Changed
- Updated to current Home Assistant 2026 best practices
- Cleaner async code following modern patterns
- Removed unused imports

### Improved
- Better code maintainability
- More future-proof implementation
- Follows latest Home Assistant development guidelines

### Testing
- Verified with Home Assistant 2026.3.0
- All sensors working correctly
- Config flow and options flow tested successfully

### Documentation
- Updated README.md with version 1.3.1 and "What's New" section
- Reorganized IMPROVEMENTS.md to show completed work and future roadmap
- Enhanced RELEASE.md with concrete examples and command references
- Created comprehensive .github/copilot-instructions.md for AI assistant guidance
- All documentation meets quality standards (clear language, accurate versioning, proper formatting)

## [1.3.1-rc.6] - 2026-03-06

### Fixed
- Options flow compatibility for Home Assistant 2026.3.0

## [1.3.1-rc.5] - 2026-03-06

### Fixed
- Options flow initialization error when opening Configure

## [1.3.1-rc.4] - 2026-03-06

### Added
- Options flow to update monitored sensors after setup

## [1.3.1-rc.3] - 2026-03-06

### Changed
- Replaced deprecated `hass.loop.create_task()` with `asyncio.create_task()`
- Replaced deprecated `hass.add_job()` with `hass.async_create_task()`
- Removed deprecated `@Throttle` decorator from sensor updates (throttling still handled by piko_holder)
- Removed unused imports: `time`, `Throttle`, and `MIN_TIME_BETWEEN_UPDATES`

### Improved
- Updated to current Home Assistant best practices
- Cleaner code following modern async patterns

## [1.3.1-rc.1] - 2026-03-06

### Added
- .gitignore with standard Python, venv, and OS ignores
- VS Code settings to silence missing import diagnostics for Home Assistant

### Changed
- Bumped integration version to 1.3.1-rc.1 for this pre-release

### Testing
- Verified release installation works as expected (2026-03-06)

## [1.3.0] - 2026-03-05

### Changed
- Simplified integration to English-only
- Removed translations folder and language files (en.json, es.json)
- Updated strings.json with complete English text and proper error messages

### Improved
- Reduced file complexity
- Easier maintenance going forward
- Clearer error messages in config flow

### Added
- Options flow strings in strings.json for future enhancements
- Complete English descriptions for all config flow steps

## [1.2.0] - 2026-03-05

### Added
- Initial baseline release
- Config flow support for easy UI-based setup
- Support for multiple sensor types (power, energy, voltage, current)
- BA sensor support for consumption monitoring
- Device registration with all sensors grouped
- String monitoring (up to 3 PV strings)
- Three-phase monitoring (L1, L2, L3)
- 30-second update interval
- Proper manifest.json with integration metadata

### Documentation
- Comprehensive README with installation and configuration instructions
- Credits to original repositories
- Development methodology disclosure

---

Based on code from:
- [@gieljnssns](https://github.com/gieljnssns/kostalpiko-sensor-homeassistant)
- [@rcasula](https://github.com/rcasula/kostalpiko-homeassistant)

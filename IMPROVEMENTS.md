# Kostal Piko Legacy - Improvement Plan

This document outlines planned improvements for the Kostal Piko Legacy integration. Each item can be tackled independently and tested before moving to the next.

## Current verification and open gaps

### Self-contained client: 2.0.0

The maintainer reports several weeks of trouble-free operation of 2.0.0-alpha.1
on one physical inverter. Model, firmware, HA version and BA presence were not
recorded; other hardware configurations remain unverified.

- Removed the `kostalpiko` pip requirement and unused `piko_holder.py`.
- Added an owned async client using HA's HTTP session and Python's HTML parser.
- Preserved all five legacy layouts and existing serial/label-based unique IDs.
- Replaced dispatcher-driven setup with awaited, entry-local sensor setup.
- Fixed the earlier 2026.3.0 options-selection failure, zero BA values, and
  stale-reading behavior on failed standard-page polls.
- Added reauthentication, 19 parser/HTTP tests, and HA regression coverage for
  reloads, two entries, optional BA, outages, malformed responses, and recovery.
- Built a prerelease ZIP and tested extraction in clean HA 2026.3.0 and 2026.10.2
  containers with no `kostalpiko` installed.
- The historical notes and design snippets below are not current implementation
  instructions.

### Completed locally for 2.0.0-alpha.1

- HA-managed automatic options reload, with no competing update listener.
- Polling interval 10-300 seconds (default 30) and per-request timeout 5-120
  seconds (default 15), shared by initial configuration and options.
- Same-serial address/credential reconfiguration and duplicate protection;
  legacy/offline identity is recovered from the device registry.
- Two-step setup with capability labels; optional missing sensors remain
  selectable rather than being permanently removed.
- Allowlisted diagnostics excluding connection/identity/raw measurement data.
- Typed config flows and local pinned Ruff/Pyright checks against HA types.
- Real 1.4.0-to-alpha process restart tests preserving registry customizations,
  plus recorder daily-reset and hourly-statistics replay across persisted storage.

These supersede the diagnostics/settings proposals below. Other physical firmware,
Energy dashboard behavior and the HACS delivery path still need testing.
CI is deliberately deferred; all validation remains local.

### Historical 1.4.0 evidence

**Reviewed:** October 20, 2026. Integration 1.4.0 passes the documented simulator
checks on HA 2026.10.2 without integration source changes. Full HA restart and
the existing simulator device were also checked in the browser.

See [the verification gap register](DEVELOPMENT.md#remaining-verification-and-documentation-gaps)
for the resolved support-floor decision, hardware testing, offline behavior, BA zero
readings, lifecycle isolation, installation testing, and CI coverage.
The design snippets below are proposals or historical notes, not tested
drop-in implementations; recheck them against the coordinator-based code
before implementing them.

**Support policy:** Home Assistant 2026.3.0 is the minimum supported version
and is declared in HACS. Older-version failures remain documented as evidence,
not as a commitment to backport fixes.
HA 2026.3.0's 1.4.0 options-selection failure is fixed in the 2.0 alpha; HA
2026.10.2 is the latest tested version, and both versions passed its expanded suite.

## Completed: Local Development Environment

**Added:** October 20, 2026 (included in 2.0.0)

- Rootless Podman instance with Home Assistant 2026.10.2 and a localhost-only web port
- Integration source mounted read-only; restart to test code changes without reinstalling
- Separate persistent test configuration, credentials, and history excluded from Git
- Configuration validation and debug logs available through the development helper
- Verified Home Assistant startup and Kostal user configuration flow
- Hardware-free HTTP simulator with live-editable readings for three PV strings,
  three AC phases, and optional BA sensors
- Real-library parser tests and a disposable HA config-flow/entity smoke test
- Integration 1.4.0 verified on HA 2026.10.2 with seven parser tests, all 20
  sensors, coordinator refresh, unload/reload, and options selection plus reload;
  no integration source changes required
- Sensor and options-flow testing can use the simulator; real firmware behavior
  still requires a physical inverter

---

## ✅ Completed in v1.4.0

### ✅ DataUpdateCoordinator Implementation (Priority 2.1)
**Released:** April 9, 2026  
**Major refactoring to modern Home Assistant patterns**

Key achievements:
- Implemented `KostalDataUpdateCoordinator` for centralized data management
- `PikoSensor` now extends `CoordinatorEntity` for automatic updates
- Removed manual update methods in favor of coordinator pattern
- Automatic retry logic and error handling with `UpdateFailed` exceptions
- More efficient updates - prevents duplicate fetches
- CoordinatorEntity reports unavailable when the coordinator detects failure;
  upstream cached readings can prevent detection of an offline inverter
- Tested and verified working with real inverter

### ✅ Error Handling Improvements (Priority 2.1) 
**Released:** April 9, 2026

- Comprehensive error handling throughout data update flow
- Better exception logging and error messages
- Recovery and availability use CoordinatorEntity; end-to-end outage detection
  still needs verification because the library can retain cached readings

---

## ✅ Completed in v1.3.1

### ✅ Remove Deprecated Code

#### 1.1 Remove CONNECTION_CLASS in config_flow.py ✅
**Status:** COMPLETED in v1.3.1-rc.4  
**File:** `custom_components/kostal/config_flow.py`  
**Action:** Removed deprecated `CONNECTION_CLASS = config_entries.CONN_CLASS_LOCAL_POLL`  
**Testing:** ✅ Config flow verified working in HA 2026.3.0

---

#### 1.2 Replace hass.loop.create_task() in __init__.py ✅
**Status:** COMPLETED in v1.3.1-rc.3  
**File:** `custom_components/kostal/__init__.py`  
**Changed from:**
```python
hass.loop.create_task(self.start_up())
```
**Changed to:**
```python
asyncio.create_task(self.start_up())
```
**Testing:** ✅ Integration loads correctly

---

#### 1.3 Replace hass.add_job() in __init__.py ✅
**Status:** COMPLETED in v1.3.1-rc.3  
**File:** `custom_components/kostal/__init__.py`  
**Changed from:**
```python
self.hass.add_job(self._asyncadd_sensors(sensors, piko))
```
**Changed to:**
```python
self.hass.async_create_task(self._asyncadd_sensors(sensors, piko))
```
**Testing:** ✅ All sensors created successfully

---

#### 1.4 Remove @Throttle Decorator ✅
**Status:** COMPLETED in v1.3.1-rc.3  
**File:** `custom_components/kostal/sensor.py`  
**Action:** Removed deprecated `@Throttle` decorator  
**Historical note:** Superseded in v1.4.0 by coordinator polling; `piko_holder.py` is no longer used.
**Testing:** ✅ Sensors update correctly every 30 seconds

---

#### 1.5 Options Flow Implementation ✅
**Status:** COMPLETED in v1.3.1-rc.4 through rc.6  
**File:** `custom_components/kostal/config_flow.py`  
**Action:** Added `KostalOptionsFlowHandler` to allow updating monitored sensors after initial setup  
**Testing:** ✅ Options flow working in HA 2026.3.0

---

#### 1.6 Add Proper Error Handling ✅
**Status:** COMPLETED in v1.4.0  
**File:** `custom_components/kostal/sensor.py`  
**Action:** Added error handling to sensor updates:
- Coordinator fetch errors are logged and raised as `UpdateFailed`
- `CoordinatorEntity` supplies availability based on coordinator success
- Manual `_update()` and `_attr_available` handling are not used in v1.4.0
**Verification gap:** Upstream swallowed errors/cached data can prevent
unavailable states; real outage behavior is not certified by the simulator checks.

---

#### 1.7 Implement DataUpdateCoordinator ✅
**Status:** COMPLETED in v1.4.0  
**Files:** `custom_components/kostal/__init__.py`, `sensor.py`  
**Action:** Migrated from manual throttling to Home Assistant's `DataUpdateCoordinator` pattern:
- Created `KostalDataUpdateCoordinator` class for centralized data fetching
- Coordinator handles 30-second update interval automatically
- `PikoSensor` now extends `CoordinatorEntity`
- Removed manual `async_update()` and `_update()` methods
- State computed from `self.coordinator.data`
- Automatic error handling with `UpdateFailed` exceptions
- `piko_holder.py` no longer used (can be removed in future cleanup)
**Benefits:**
- Automatic retry logic on communication failures
- More efficient updates (prevents duplicate fetches)
- Better error handling and logging
- Follows modern HA best practices
**Testing:** ✅ Tested and verified working with real Kostal Piko inverter

---

## Priority 2: Future Enhancements

### 2.1 Add Device Diagnostics
**Priority:** Low  
**Benefit:** Better debugging capabilities for users and developers  
**File:** `custom_components/kostal/diagnostics.py` (new)  
**Action:** Implement diagnostics integration to export configuration and sensor data  
**Testing:** Download diagnostics from device page in HA

---

### 2.2 Configurable Connection Settings
**Priority:** Medium  
**Benefit:** Allow users to customize network behavior and polling frequency based on their setup  
**Files:** `custom_components/kostal/__init__.py`, `config_flow.py`, `const.py`

#### 2.2.1 Configurable Update Interval
**Current:** Hard-coded 30-second update interval in coordinator  
**Action:** 
- Add update interval to config flow (both initial setup and options flow)
- Add configuration option with default of 30 seconds
- Allow range of 10-300 seconds (configurable via UI)
- Pass interval to coordinator initialization

**Implementation:**
```python
# In const.py
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 300

# In config_flow.py - add to schema
vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
)

# In __init__.py - coordinator initialization
self.coordinator = KostalDataUpdateCoordinator(
    hass, 
    piko,
    timedelta(seconds=conf.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
)
```

**Testing:** 
- Verify default 30-second interval works
- Test with different intervals (10s, 60s, 120s)
- Confirm options flow allows updating interval
- Verify inverter isn't overloaded with frequent requests

#### 2.2.2 Configurable Request Timeout
**Current:** Uses kostalpiko library default timeout (typically 10-30 seconds)  
**Action:**
- Add timeout configuration to config flow and options flow
- Pass timeout to Piko class initialization
- Default: 30 seconds, Range: 5-120 seconds

**Use Cases:**
- Remote monitoring over VPN or slow networks (increase timeout)
- Quick failure detection for automations (decrease timeout)
- WiFi interference or unstable connections (increase timeout)

**Implementation:**
```python
# In const.py
DEFAULT_TIMEOUT = 30
MIN_TIMEOUT = 5
MAX_TIMEOUT = 120

# In config_flow.py - add to schema
vol.Optional(CONF_TIMEOUT, default=DEFAULT_TIMEOUT): vol.All(
    vol.Coerce(int), vol.Range(min=MIN_TIMEOUT, max=MAX_TIMEOUT)
)

# In __init__.py - Piko initialization
piko = Piko(
    conf[CONF_HOST], 
    conf[CONF_USERNAME], 
    conf[CONF_PASSWORD],
    timeout=conf.get(CONF_TIMEOUT, DEFAULT_TIMEOUT)
)
```

**Testing:**
- Test with default timeout
- Test with low timeout (5s) to verify quick failure
- Test with high timeout (60s) over slow network
- Verify error messages are clear when timeout occurs

---

### 2.3 Improve Config Flow Error Handling
**File:** `custom_components/kostal/config_flow.py`  
**Function:** `_check_host()` (line ~62)  
**Current:** Only catches `ConnectTimeout` and `HTTPError`  
**Action:** Add broader exception handling:
```python
def _check_host(self, host, username, password) -> bool:
    """Check if we can connect to the kostal inverter."""
    try:
        piko = Piko(host, username, password)
        response = piko._get_info()
        return True
    except (ConnectTimeout, HTTPError) as e:
        _LOGGER.error("Connection error: %s", e)
        self._errors[CONF_HOST] = "could_not_connect"
        return False
    except Exception as e:
        _LOGGER.error("Unexpected error: %s", e)
        self._errors[CONF_HOST] = "unknown_error"
        return False
```
**Testing:** Try various connection scenarios (wrong IP, wrong password, invalid URL).

---

## Priority 3: Clean Up Unused Code

### 3.1 Remove Unused Exception Classes
**File:** `custom_components/kostal/config_flow.py`  
**Lines:** ~145-150 (REMOVED)
**Status:** Completed and tested on 2026-03-06
**Action:** Deleted classes as they were never used:
```python
class CannotConnect(exceptions.HomeAssistantError):
    """Error to indicate we cannot connect."""

class InvalidAuth(exceptions.HomeAssistantError):
    """Error to indicate there is invalid auth."""
```
**Testing:** Config flow still works normally.

---

### 3.2 Remove Unused Import
**File:** `custom_components/kostal/sensor.py`  
**Line:** ~11  
**Current:**
```python
from homeassistant.helpers.entity import Entity
```
**Action:** Delete this import line.  
**Status:** Completed and tested on 2026-03-06  
**Testing:** Verify no errors when reloading integration.

---

### 3.3 Remove or Implement clean() Method
**File:** `custom_components/kostal/__init__.py`  
**Line:** ~133  
**Option A (Simple):** Delete the empty method entirely.  
**Option B (Better):** Implement cleanup:
```python
async def clean(self):
    """Clean up."""
    await self.hass.config_entries.async_unload_platforms(
        self.config_entry, ["sensor"]
    )
```
**Status:** Completed (cleanup implemented) on 2026-03-06
**Testing:** Add/remove integration and verify no resource leaks or errors.

---

## Priority 4: Implement DataUpdateCoordinator (Advanced)

**Complexity:** High - involves significant refactoring  
**Impact:** High - better architecture, easier maintenance

### 4.1 Create Coordinator Class
**File:** Create new file `custom_components/kostal/coordinator.py`  
**Action:** Implement a coordinator to manage data updates:
```python
"""DataUpdateCoordinator for Kostal Piko."""
from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .piko_holder import PikoHolder

_LOGGER = logging.getLogger(__name__)

class KostalDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching Kostal Piko data."""

    def __init__(self, hass: HomeAssistant, piko: PikoHolder):
        """Initialize."""
        self.piko = piko
        
        super().__init__(
            hass,
            _LOGGER,
            name="Kostal Piko",
            update_interval=timedelta(seconds=30),
        )

    async def _async_update_data(self):
        """Fetch data from Kostal Piko."""
        try:
            await self.hass.async_add_executor_job(self.piko.update)
            return {
                "data": self.piko.data,
                "ba_data": self.piko.ba_data,
            }
        except Exception as err:
            raise UpdateFailed(f"Error communicating with inverter: {err}")
```

### 4.2 Update __init__.py to Use Coordinator
**File:** `custom_components/kostal/__init__.py`  
**Action:** Refactor `KostalInstance` to create and use coordinator.

### 4.3 Update sensor.py to Use Coordinator
**File:** `custom_components/kostal/sensor.py`  
**Action:** 
- Remove `@Throttle` decorator
- Remove manual update logic
- Use coordinator data instead
- Inherit from `CoordinatorEntity`

**Testing:**
- Verify all sensors still update every 30 seconds
- Check that when inverter is offline, all sensors become unavailable together
- Verify logs show proper error messages

---

## Priority 5: Add Options Flow

**Complexity:** Medium  
**Impact:** High - better user experience

### 5.1 Add async_step_init in config_flow.py
**File:** `custom_components/kostal/config_flow.py`  
**Action:** Add this method to `KostalConfigFlow` class:
```python
@staticmethod
@callback
def async_get_options_flow(config_entry):
    """Get the options flow."""
    return KostalOptionsFlowHandler(config_entry)
```

### 5.2 Create Options Flow Handler
**File:** `custom_components/kostal/config_flow.py`  
**Action:** Add new class at the end of file:
```python
class KostalOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow."""

    def __init__(self, config_entry):
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_MONITORED_CONDITIONS,
                        default=self.config_entry.options.get(
                            CONF_MONITORED_CONDITIONS,
                            self.config_entry.data.get(CONF_MONITORED_CONDITIONS, []),
                        ),
                    ): cv.multi_select(SUPPORTED_SENSOR_TYPES),
                }
            ),
        )
```

**Testing:**
- Go to Settings → Devices & Services → Kostal Piko
- Click "Configure"
- Change monitored conditions
- Verify sensors are added/removed accordingly

---

## Priority 6: Improve Data Handling

### 6.1 Replace if-elif Chain with Dictionary Mapping
**File:** `custom_components/kostal/sensor.py`  
**Function:** `_update()` (line ~131)  
**Action:** Create mapping at class level:
```python
# Add to PikoSensor class __init__ or as class variable
SENSOR_METHODS = {
    "current_power": lambda d: d.get_current_power(),
    "total_energy": lambda d: d.get_total_energy(),
    "daily_energy": lambda d: d.get_daily_energy(),
    "string1_voltage": lambda d: d.get_string1_voltage(),
    "string1_current": lambda d: d.get_string1_current(),
    # ... add all others
}

BA_SENSOR_METHODS = {
    "solar_generator_power": lambda d: d.get_solar_generator_power(),
    "consumption_phase_1": lambda d: d.get_consumption_phase_1(),
    # ... add all BA sensors
}
```

Then replace the if-elif chain:
```python
def _update(self):
    """Update data."""
    self.piko.update()
    data = self.piko.data
    ba_data = self.piko.ba_data

    if data is not None and self.type in self.SENSOR_METHODS:
        self._state = self.SENSOR_METHODS[self.type](data)
    
    if ba_data is not None and self.type in self.BA_SENSOR_METHODS:
        self._state = self.BA_SENSOR_METHODS[self.type](ba_data) or "No BA sensor installed"
```

**Testing:** Verify all sensors still update with correct values.

---

## Priority 7: Simplify to English-Only (COMPLETED + TESTED)

**Decision:** Remove all translation files and use English only in strings.json
**Status:** Completed and tested on 2026-03-06

### 7.1 Update strings.json with English text
**File:** `custom_components/kostal/strings.json`  
**Action:** Replace reference keys with actual English text and add missing error messages:
```json
{
  "title": "Kostal Piko (Legacy)",
  "config": {
    "step": {
      "user": {
        "title": "Kostal Piko Setup",
        "description": "Set up your Kostal Piko inverter",
        "data": {
          "name": "Name",
          "host": "Host (e.g., http://192.168.1.100)",
          "username": "Username",
          "password": "Password",
          "monitored_conditions": "Monitored Conditions"
        }
      }
    },
    "error": {
      "could_not_connect": "Could not connect to inverter. Check host, username, and password.",
      "host_exists": "This host is already configured.",
      "unknown_error": "Unexpected error occurred."
    },
    "abort": {
      "host_exists": "This host is already configured."
    }
  },
  "options": {
    "step": {
      "init": {
        "title": "Kostal Piko Options",
        "description": "Configure which sensors to monitor",
        "data": {
          "monitored_conditions": "Monitored Conditions"
        }
      }
    }
  }
}
```

### 7.2 Remove translations folder
**Action:** Delete the entire `custom_components/kostal/translations/` folder and its contents (en.json, es.json).  
**Why:** Simplifies maintenance and reduces unnecessary files since integration will only support English.

**Testing:** 
- Restart Home Assistant
- Try adding a new integration instance through UI
- Verify text appears correctly in config flow
- Test error messages (wrong IP, wrong password)

---

## Priority 8: Add Diagnostics Support

### 8.1 Create diagnostics.py
**File:** Create new file `custom_components/kostal/diagnostics.py`  
**Action:**
```python
"""Diagnostics support for Kostal Piko."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict:
    """Return diagnostics for a config entry."""
    instance = hass.data["kostal"][entry.entry_id]
    
    return {
        "entry_data": {
            "host": entry.data.get("host"),
            "username": entry.data.get("username"),
            "monitored_conditions": entry.data.get("monitored_conditions"),
        },
        "piko_info": {
            "serial": instance.piko.data.serial_number if instance.piko.data else None,
            "model": instance.piko.data.model if instance.piko.data else None,
        },
        "data_available": instance.piko.data is not None,
        "ba_data_available": instance.piko.ba_data is not None,
    }
```

**Testing:** Go to device page, click "Download diagnostics" and verify file downloads.

---

## Priority 9: Improve Unique IDs

### 9.1 Use Slugified Unique IDs
**File:** `custom_components/kostal/sensor.py`  
**Function:** `unique_id` property (line ~115)  
**Current:**
```python
return "{} {}".format(self.serial_number, self._sensor)
```
**Change to:**
```python
from homeassistant.util import slugify

@property
def unique_id(self):
    """Return unique id based on device serial and variable."""
    return f"{slugify(str(self.serial_number))}_{slugify(self.type)}"
```
**Testing:** 
- **Warning:** Changing unique IDs will create duplicate entities!
- Only implement if creating a new major version
- Or add migration logic to update entity registry

---

## Priority 10: Add Entity Categories

### 10.1 Categorize Diagnostic Sensors
**File:** `custom_components/kostal/const.py`  
**Action:** Add entity category to SENSOR_TYPES:
```python
from homeassistant.helpers.entity import EntityCategory

SENSOR_TYPES = {
    "solar_generator_power": ["Solar generator power", UnitOfPower.WATT, "mdi:solar-power", None],
    # ... power/energy sensors with None category
    "status": ["Status", None, "mdi:solar-power", EntityCategory.DIAGNOSTIC],
    "string1_voltage": ["String 1 voltage", UnitOfElectricPotential.VOLT, "mdi:current-ac", EntityCategory.DIAGNOSTIC],
    # ... mark voltage/current as diagnostic
}
```

### 10.2 Use Category in Sensor
**File:** `custom_components/kostal/sensor.py`  
**Action:** In `__init__()`:
```python
self._attr_entity_category = SENSOR_TYPES[self.type][3] if len(SENSOR_TYPES[self.type]) > 3 else None
```

**Testing:** Verify diagnostic sensors appear in separate section on device page.

---

## Testing Checklist

After each change, perform these tests:

- [ ] Integration loads without errors
- [ ] Config flow works for new installations
- [ ] All selected sensors appear and update
- [ ] Sensors show correct values
- [ ] Device page shows correct info
- [ ] Integration can be removed cleanly
- [ ] Check logs for warnings/errors
- [ ] Test with inverter offline; check for stale cached readings and whether sensors become unavailable
- [ ] Test with inverter back online (sensors recover)

---

## Version History

Track version changes:
- **1.2.0** - Baseline release
- **1.3.0** - Historical release (English-only, removed translations)
- **1.3.1** - Released modernization and options-flow fixes
- **1.4.0** - DataUpdateCoordinator implemented
- **2.0.0** - Self-contained client, local simulator tooling, and HA verification

---

## Notes

- Test each change individually before moving to the next
- Create git commits after each successful change
- Keep a backup before making changes
- Test with your actual hardware between changes
- Consider creating a dev branch for testing

---

## Future Enhancements

Ideas for future versions:
- Add support for discovery (if possible)
- Add energy dashboard integration
- Add inverter configuration entities
- Add service to refresh data on demand
- Add support for multiple inverters
- Expand existing parser and HA smoke tests to cover the verification gaps above
- Add GitHub Actions for validation

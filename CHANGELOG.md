# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.2.9] - 2026-12-24

### Fixed

- Reject non-level battery measurements (including power, energy, current,
  temperature, cycle counts, and charge-state sensors) in the name fallback.
  Preserve explicit battery attributes and valid zero/one percent readings.
  Interpret auxiliary measurement markers after the battery token, so device
  names such as temperature or power sensors do not hide real batteries.
- Ignore self-originated and irrelevant registry events; batch structural
  rediscovery in a ten-second window.
- Update only the affected physical-device source group when its battery
  reading changes, without rescanning Home Assistant or rewriting tracking
  storage. Manual rescans remain immediate.
- Notify listeners when reconciliation changes tracking metadata even if
  the discovered source data is unchanged.
- Add regression and high-volume event tests for issue #55.

## [2.2.8] - 2026-12-24

### Added

- Add CR2450, CR2477, and CR3032 to the battery type dropdown (#61, #63).

## [2.2.7] - 2026-12-10

### Fixed

- Batch battery and registry events into refreshes outside the current Home Assistant event dispatch.
- Skip publishing unchanged entity states and attributes to reduce startup event bursts.

## [2.2.6] - 2026-12-03

### Fixed

- Honor device exclusions for possible battery replacement alerts and dismiss existing alerts for excluded devices.
- Remove all per-device tracking entities for excluded devices and restore them with their saved values when the device is included again.

## [2.2.5] - 2026-12-03

### Fixed

- Classify Battery Devices Monitor as a service so Home Assistant shows its existing configuration and entities under Integrations.

## [2.2.4] - 2026-11-29

### Fixed

- Possible battery replacement notifications open the overview of the device associated with the **Battery changed** button, including when multiple integrations expose the same physical device.

## [2.2.3] - 2026-11-09

### Changed
- Added the sensor category and helper integration type used by the Home Assistant 2026.11 Marketplace.

## [2.2.2] - 2026-11-05

### Fixed

- Replaced the deprecated device registry `DeviceEntry.config_entries` access with the singular `DeviceEntry.config_entry_id`, preserving Zigbee integration detection and compatibility with Home Assistant 2027.10.0 and later.

## [2.2.1] - 2026-10-20

### Added
- A battery level increase of more than 50 percentage points now creates a per-device persistent notification warning of a possible battery replacement.
- The notification links directly to the device's **Battery changed** button and is dismissed automatically when that button resets the last-change counter.

### Changed
- Startup discovery and newly discovered devices establish the comparison baseline without producing replacement alerts. Unavailable readings are ignored, and increases of exactly 50 percentage points do not trigger an alert.
- Renamed **Battery number** to **Battery quantity** in every bundled translation and migrated the internal translation key and unique ID from `battery_number` to `battery_quantity`. Existing entity IDs and stored values are preserved for seamless upgrades.

### Fixed
- Per-device last-change, battery-changed, battery-type, and battery-number entities no longer become unavailable merely because their live battery source temporarily disappears; their values and controls remain backed by persistent tracking metadata.

## [2.2.0] - 2026-10-08

### Changed
- Replaced the compatibility-layer `voluptuous` imports with direct `probatio` imports for config-flow and service-action schema validation.
- Replaced the Voluptuous development dependency with Probatio 0.11.4 and aligned the test environment with Home Assistant 2026.9.
- Minimum supported Home Assistant version is now 2026.9.0, the first release that uses Probatio as its validation engine.

### Fixed
- Preserved the established `sensor.battery_monitor_status` entity ID on clean installations under Home Assistant 2026.9's entity naming rules.
- Handled Home Assistant child device registry entries without reading the parent-only `connections` attribute.

## [2.1.3] - 2026-09-20

### Fixed
- Per-device tracking entities are now assigned directly to each existing Home Assistant device, without exposing foreign identifiers through `DeviceInfo` or registering additional devices under Battery Devices Monitor.
- Migration removes legacy synthetic tracking devices and detaches Battery Devices Monitor from physical devices incorrectly claimed by versions 2.1.1 and 2.1.2, while preserving those devices under their original integrations.
- Battery type choices no longer duplicate quantity (for example, `3x AA`); legacy combined values are migrated to battery type `AA` and battery number `3`.
- Every setup removes obsolete tracking entities and synthetic devices, then active tracking entities are reassigned to the original August, ZHA, or other owning integration device. This idempotent cleanup also repairs installations which already attempted to load v2.1.3.
- Reloads recover each device's existing tracking ID from the entity registry when registry cleanup changes its discovery aliases, preventing duplicate tracking entities and preserving stored battery metadata.
- Entities created by Battery Devices Monitor are excluded from battery discovery even when attached to a real device, preventing recursive discovery and tracking-ID replacement on refresh or reload.

## [2.1.2] - 2026-09-19

### Fixed
- Tracking entities are attached only to an existing Home Assistant device; the integration no longer creates duplicate “battery tracking” devices and removes legacy synthetic devices during migration.
- Removed the obsolete free-text battery-type entity, leaving the battery-type dropdown as the single editor.
- Devices whose metadata explicitly identifies mains, AC, DC, or wired power are excluded from battery discovery.

## [2.1.1] - 2026-09-19

### Added
- Battery types are automatically read from common device attributes or dedicated battery type/size/model entities.
- Per-device dropdowns provide common battery types and a battery quantity from 1 to 16, while preserving values supplied by integrations.
- Battery quantity is detected from common count/quantity attributes or dedicated entities when available.

### Changed
- Replaced the elapsed-day “Battery Age” display with a “Last Battery Change” timestamp and renamed “Reset Battery Age” to “Battery Changed”. Existing unique IDs remain stable.
- Battery tracking, replacement, text, type, and quantity entities are attached to their corresponding Home Assistant physical device instead of a separate battery-tracking device whenever registry identity is available.

## [2.1.0] - 2026-09-17

### Added
- **Per-device battery lifetime counter**: every deduplicated physical device now receives a duration sensor that reports the number of complete days since its battery tracking began or was last reset.
- **Battery replacement button**: each tracked device has a button that immediately resets its lifetime counter to zero when a battery is replaced.
- **Battery type field**: each tracked device has a text entity where users can record the installed battery model or format, such as `CR2032`, `2x AA`, or `Li-ion 18650`.
- Persistent storage for replacement dates, battery types, and source aliases. Tracking survives Home Assistant restarts and remains associated when the selected source entity or integration changes.
- Battery age and battery type are included in integration diagnostics.

### Changed
- Added the Home Assistant `text` platform and logical battery-tracking devices containing the duration sensor, reset button, and battery type field.
- Battery age sensors refresh hourly and update immediately after a manual reset.
- Added translated names for the new entities in English, Spanish, German, French, and Portuguese.

## [2.0.0] - 2026-08-20

### Added
- **Cross-integration physical-device deduplication**: battery sources are grouped by Home Assistant `device_id`, normalized hardware connections/identifiers, and conservative unambiguous name-and-area matches across distinct integrations. This covers devices exposed simultaneously through integrations such as August/Legrand or Ring/MQTT when sufficient identity metadata is available.
- **Deterministic source priority**: standards-compliant percentage sensors are preferred over battery attributes, legacy entity-ID heuristics, and binary `battery_low`/status entities. Equally reliable percentage sources use the lowest value to avoid hiding a low battery.
- **Runtime tests** for percentage-versus-low selection, cross-integration grouping, invalid values, Home Assistant setup, stable entity ID, event behavior, and reactive updates.
- Diagnostics now include the selected entity, all grouped source entities, source integrations, and source count for each physical device.

### Changed
- Replaced full-state rescans from the sensor entity with an event-driven `DataUpdateCoordinator` stored in `ConfigEntry.runtime_data`.
- Battery and registry changes now trigger an immediate coordinated refresh without periodic polling.
- Service actions are registered in `async_setup`, validated with schemas, and return translated validation errors.
- Exclusion choices include unavailable battery devices and migrate legacy source IDs to the canonical grouped device ID.
- Battery values must be finite percentages between 0 and 100; voltage, health, and numeric `battery_low` entities are no longer misreported as percentages.
- Minimum supported Home Assistant version is now 2024.4.0.

### Fixed
- **Automatic updates**: replaced the ineffective `async_track_state_change_event("*")` listener, which treated `*` as a literal entity ID and did not receive battery state changes.
- Devices with both percentage and unavailable/low-status entities no longer appear twice.
- A second config-flow attempt now aborts as already configured instead of being converted to an unknown error.
- Diagnostics now resolve the actual stable `sensor.battery_monitor_status` entity through the entity registry.
- Added the missing Spanish translation for the exclusion step and translated service-action validation errors in every bundled language.

## [1.9.13] - 2026-06-23

### Fixed
- **Clean-install sensor entity creation/ID consistency**: the main sensor now keeps the legacy naming mode so fresh installations create the expected entity ID (`sensor.battery_monitor_status`) instead of a device-name-prefixed variant.

## [1.9.12] - 2026-05-07

### Changed
- **Sensor list entries no longer include `id`**: entries in `devices_below_threshold`, `devices_above_threshold`, and `devices_without_battery_info` now expose only `name`, `area`, and `battery_level` (`null` for unavailable battery values), reverting the structure change introduced in v1.9.11. The `entity_id` (e.g. `sensor.puerta_bateria`) required by ZHA Toolkit's Handle Join action remains exclusively in the event payloads (`battery_devices_monitor_battery_unavailable` and `battery_devices_monitor_zigbee_battery_unavailable`).

## [1.9.11] - 2026-05-07

### Added
- **New event `battery_devices_monitor_zigbee_battery_unavailable`**: Fired when a Zigbee device appears in `devices_without_battery_info`. Event payload includes `id`/`device_id`, `entity_id`, `name`, and `zigbee_identifier` (when available), enabling automations such as ZHA Toolkit recovery/rejoin flows.

### Changed
- **Device structure in sensor lists now includes `id`**: entries in `devices_below_threshold`, `devices_above_threshold`, and `devices_without_battery_info` now expose `name`, `id`, `area`, and `battery_level` (`null` for unavailable battery values).
- Existing events now include `id`/`device_id` in payloads for improved automation targeting.

## [1.9.10] - 2026-04-28

### Added
- **French translation** (`translations/fr.json`): full UI and service translations in French.

## [1.9.9] - 2026-04-27

### Fixed
- **Devices appearing in both `devices_above_threshold` and `devices_without_battery_info`**: A device that already has a valid battery level (and is therefore listed in `devices_above_threshold` or `devices_below_threshold`) is now correctly excluded from `devices_without_battery_info`. The root cause was that some physical devices expose multiple entities — one entity with a readable battery value and another with an unavailable battery attribute — sharing the same `device_id`. The fix skips any device in the "without battery info" pass when the device is already present in the main battery-devices dictionary.

## [1.9.8] - 2026-04-27

### Changed
- **Hybrid battery-entity detection with `device_class: battery` as primary method**: Battery entities are now identified first by their Home Assistant `device_class` attribute (value `"battery"`), which is a language-independent enum defined by HA itself. This makes detection robust against entity-ID or friendly-name changes caused by locale or integration updates.
  - **Primary**: If `device_class == "battery"`, the entity's state value is used directly as the battery level (0–100 %). This covers all modern integrations that expose a dedicated battery sensor.
  - **Fallback 1**: Well-known attribute names (`battery_level`, `battery`, `Battery`) are still checked for devices that report battery as an attribute on their main entity (common in Zigbee/Z-Wave devices).
  - **Fallback 2**: The existing entity-ID heuristic (`"battery" in entity_id`) is kept as a last resort for legacy devices, but is no longer the primary detection mechanism.
  - Deduplication by `device_id` already present in `get_all_battery_devices` ensures a device is never counted twice even when both a `device_class: battery` sensor and a `battery_level` attribute are present on different entities of the same physical device.
- Added `BATTERY_DEVICE_CLASS` constant to `const.py` to avoid magic strings and centralise the device-class value used in detection logic.

## [1.9.7] - 2026-04-26

### Added
- **Rescan button on the device control page**: A new `button` entity (`EntityCategory.CONFIG`) is now registered under the same device as the sensor. It appears in the **Configuration** subsection of the device page (`/config/devices/device/<id>`) with a refresh icon, and pressing it triggers an immediate rescan of all battery entities — equivalent to calling the `rescan_battery_devices` service but accessible directly from the UI.

## [1.9.6] - 2026-04-26

### Added
- **Portuguese translation** (`translations/pt.json`): full UI and service translations in Brazilian Portuguese.
- **German translation** (`translations/de.json`): full UI and service translations in German.

## [1.9.5] - 2026-04-26

### Added
- **New service `rescan_battery_devices`**: Forces an immediate rescan of all battery entities. This is useful when a device has been reconfigured and its battery entity ID has changed, causing the sensor to remain in "Warning" state. Calling this service triggers a fresh scan and updates the sensor state right away, without having to wait for the next automatic update or restart Home Assistant.

## [1.9.4] - 2026-03-30

### Fixed
- **HACS validation error**: removed invalid `domains` and `iot_class` fields from `hacs.json`. These fields are only valid in `manifest.json` and were causing `<Validation hacsjson>` to fail with "extra keys not allowed".

## [1.9.3] - 2026-03-24

### Fixed
- **Critical fix: reconfiguring the integration no longer causes Home Assistant to appear to restart**. The `async_reload_entry` function was manually calling `async_unload_entry` and `async_setup_entry` instead of using Home Assistant's proper config entry reload API. The direct call to `async_unload_entry` skipped the HA config entry manager lifecycle, meaning the `entry._on_unload` callbacks (which remove the options update listener) were never triggered. This caused update listeners to accumulate — after N options changes there were N+1 listeners — each triggering a full reload on the next change, leading to exponentially cascading reloads that disrupted Home Assistant.
  - Changed `async_reload_entry` to call `hass.config_entries.async_reload(entry.entry_id)`, which goes through the proper HA config entry manager lifecycle and correctly triggers `_on_unload` callbacks before re-running setup.

## [1.9.2] - 2026-02-17

### Added
- **Warning state for the sensor**. The sensor now has three possible states: OK, Warning, and Problem.
  - **Warning**: When there are no devices in `devices_below_threshold` but there are devices in `devices_without_battery_info`
  - **Problem**: When there are devices in `devices_below_threshold` (regardless of devices without battery info)
  - **OK**: When there are no devices with low battery and no devices without battery info

### Changed
- **devices_without_battery_info_status attribute** now uses "Warning" instead of "Problem" when devices without battery info are present
- **Icon handling** updated to show `mdi:battery-alert-variant-outline` for Warning state

## [1.9.1] - 2026-02-16

### Fixed
- **Critical fix for TypeError when accessing integration options**. The `async_get_options_flow()` method was incorrectly passing `config_entry` as an argument to `OptionsFlowHandler()` constructor, but the parent class `config_entries.OptionsFlow` provides `config_entry` as a property, not via `__init__`. This caused a `TypeError: OptionsFlowHandler() takes no arguments` when users tried to access the integration's options flow.
  - Removed the `config_entry` argument from `OptionsFlowHandler()` instantiation in `async_get_options_flow()`
  - The `config_entry` property remains accessible throughout the options flow lifecycle via the parent class's property
  - This completes the fix started in v1.8.11 and ensures the v1.9.0 rewrite fully follows Home Assistant's OptionsFlow pattern

## [1.9.0] - 2026-02-16

### Changed
- **Complete rewrite of config_flow.py from scratch** to eliminate 500 Internal Server Error issues during integration reconfiguration. The new implementation incorporates all lessons learned from previous versions:
  - Eliminated mixin pattern in favor of module-level helper functions with explicit `hass` parameter, improving type safety and reducing complexity
  - Centralized battery device fetching logic in `_get_battery_devices_safe()` function with comprehensive error handling that always returns a valid dict (never None)
  - Centralized schema creation in `_create_threshold_schema()` and `_create_devices_schema()` functions to eliminate code duplication
  - Improved device filtering in `_create_devices_schema()` to prevent validation errors when excluded devices no longer exist in Home Assistant
  - Enhanced error handling with granular try-except blocks that catch and log all exceptions with full stack traces
  - All error paths return functional forms with user-friendly error messages instead of causing 500 errors
  - Simplified OptionsFlowHandler to remove redundant code and improve maintainability
  - Proper async/await patterns throughout to ensure correct operation within Home Assistant's event loop
  - Better logging with debug and info level messages to facilitate troubleshooting
  - Code structure optimized for readability and future maintenance

### Fixed
- HTTP 500 error when reconfiguring the integration through the UI. The previous v1.8.11 fixes were incomplete. This complete rewrite addresses all edge cases that could cause 500 errors:
  - Schema creation failures now have proper fallbacks
  - Device fetching errors are caught and return empty dict instead of propagating
  - Config entry access is properly protected with safe defaults
  - All form rendering paths are guaranteed to succeed even in error conditions

## [1.8.11] - 2026-02-16

### Fixed
- **Critical fix for AttributeError in OptionsFlowHandler**. The `OptionsFlowHandler.__init__` method was attempting to set `self.config_entry = config_entry`, but `config_entry` is a read-only property inherited from `config_entries.OptionsFlow` without a setter. This caused an `AttributeError: property 'config_entry' of 'OptionsFlowHandler' object has no setter` when users tried to access the integration's options flow.
  - Removed the custom `__init__` method from `OptionsFlowHandler`
  - The parent class `config_entries.OptionsFlow` automatically handles the `config_entry` parameter passed from `async_get_options_flow()`
  - The `config_entry` property is now properly accessible via the parent class's property getter
  - This follows the standard Home Assistant pattern where OptionsFlow subclasses don't need to override `__init__`

## [1.8.10] - 2026-02-16

### Fixed
- **Critical fix for 500 Internal Server Error during integration configuration**. Home Assistant's config flow system expects specific class names: `FlowHandler` for ConfigFlow and `OptionsFlowHandler` for OptionsFlow. The integration was using custom names (`BatteryDevicesMonitorConfigFlow` and `BatteryDevicesMonitorOptionsFlow`), causing 500 errors when users attempted to configure or modify the integration.
  - Renamed `BatteryDevicesMonitorConfigFlow` → `FlowHandler`
  - Renamed `BatteryDevicesMonitorOptionsFlow` → `OptionsFlowHandler`
  - Updated return type annotation in `async_get_options_flow()` to match Home Assistant conventions
  - The implementation now follows the standard pattern used by Home Assistant integrations like SonoffLAN

## [1.8.9] - 2026-02-16

### Fixed
- **Critical fix for persistent 500 Internal Server Error during integration reconfiguration**. Following the proven pattern from the Midea AC LAN integration, the options flow now filters the excluded devices list to only include devices that currently exist in Home Assistant. Previously, if a device was excluded and then removed from Home Assistant, the options flow would fail with a 500 error when trying to display the form because `cv.multi_select()` received a default value containing device IDs that no longer existed in the available devices dictionary.
  - Implemented device filtering using set intersection: `set(battery_devices.keys()) & set(current_excluded)` following the midea_ac_lan pattern (lines 957-963)
  - The filtered list (`valid_excluded`) is now used as the default value in the form schema instead of the raw `current_excluded`
  - Added debug logging to track how many devices were filtered
  - Added explanatory comments referencing the midea_ac_lan pattern
  - This ensures the multi-select validator always receives valid device IDs, preventing validation errors and 500 responses

## [1.8.8] - 2026-02-15

### Fixed
- **Resolved persistent 500 Internal Server Error during integration reconfiguration**. The options flow now has robust, granular error handling that prevents cascading failures. Previously, if any exception occurred (e.g., fetching devices, reading config), the error handler itself could fail when trying to access `self.config_entry.options`, causing a 500 error with no logging.
  - Split error handling into separate try-catch blocks for each operation (read config, fetch devices, build schema, save)
  - Added safe fallbacks: defaults for config values, empty dict for device list, minimal schema on failure
  - Each error path logs with `exc_info=True` and returns a functional form with user-friendly error messages
  - Error messages now properly displayed in both config and options flows with translations (English and Spanish)

### Added
- **Diagnostics support** following Home Assistant best practices for easier troubleshooting
  - Implements `async_get_config_entry_diagnostics` as per Home Assistant specification
  - Provides comprehensive diagnostic data: configuration details, battery devices with exclusion status, devices without battery info, current sensor state
  - Home Assistant automatically detects diagnostics support through the diagnostics.py file
  - Includes error handling to prevent diagnostics from failing
- **Enhanced error messages** for better user experience
  - Added "unknown" error: Generic error for unexpected issues
  - Added "cannot_connect" error: Specific error for device fetching issues
  - Error messages available in English and Spanish translations

### Changed
- Reviewed TuyaLocal integration patterns to ensure robust error handling follows Home Assistant best practices

## [1.8.7] - 2026-02-15

### Fixed
- **Enhanced error logging for configuration flow 500 errors**. Despite the fixes in v1.8.6 addressing async/sync issues, the 500 Internal Server Error could still occur for other reasons but was not being logged. This update adds comprehensive try-except blocks with full error logging to all configuration flow step functions (`async_step_user`, `async_step_exclude_devices`, `async_step_init`) and to `async_setup_entry`. Now any exception that occurs during configuration or setup will be logged with full stack traces (`exc_info=True`), making it possible to diagnose the root cause of 500 errors.
  - Added try-except blocks with error logging to all async step functions in config flow
  - Added try-except block with error logging to async_setup_entry
  - Error handlers return user-friendly error forms instead of causing 500 errors
  - Added debug logging at entry points of each step function to trace execution flow
  - All exceptions are now caught and logged, enabling proper diagnosis of configuration issues

## [1.8.6] - 2026-02-15

### Fixed
- **Critical fix for HTTP 500 Internal Server Error** that persisted despite previous attempts. The root cause was a sync/async mismatch where synchronous utility functions were calling Home Assistant's async registry methods (`er.async_get()`, `dr.async_get()`, `ar.async_get()`) without proper async context. This caused the event loop to fail silently, resulting in 500 errors when loading the configuration flow.
  - Converted `get_all_battery_devices()`, `get_device_info()`, and `get_devices_without_battery_info()` to async functions
  - Updated all call sites in `config_flow.py` and `sensor.py` to properly await these async functions
  - The integration now correctly operates within Home Assistant's async event loop

### Added
- Comprehensive debug logging throughout the integration to help diagnose future issues:
  - Debug logs in config flow steps showing when device selection is initiated
  - Debug logs in utility functions showing number of devices found
  - Error logs with full exception traces for all error conditions
  - All logs properly initialized at module level for optimal performance

## [1.8.5] - 2026-02-15

### Fixed
- HTTP 500 error when reconfiguring the integration through the UI. Added comprehensive error handling and logging in config flow to catch and log exceptions, preventing the integration from crashing when trying to retrieve battery devices. The config flow now gracefully handles errors and returns an empty device list instead of failing with a 500 error.

## [1.8.2] - 2026-02-13

### Fixed
- Entities with "Battery Devices Monitor" in their name are now completely excluded from all monitoring processes. This resolves issues where devices or entities named "Battery Devices Monitor" were incorrectly appearing in the `devices_without_battery_info` list.

## [1.8.1] - 2026-02-13

### Fixed
- Battery Devices Monitor integration and other non-device entities (automations, scenes, scripts) are no longer incorrectly included in `devices_without_battery_info` attribute. The heuristic detection that checks for "battery" in entity_id now properly excludes automation, scene, and script entities even if they contain "battery" in their name.

### Changed
- Battery levels in sensor attributes (`devices_above_threshold` and `devices_below_threshold`) and events are now rounded to integers instead of showing decimal values.
- README documentation clarified that `devices_above_threshold` uses `battery >= threshold` and `devices_below_threshold` uses `battery < threshold`. Code logic has always been correct.

## [1.8.0] - 2026-02-13

### Added
- New service `get_devices_without_battery_info` that returns a formatted list of devices with battery but whose value is unavailable, unknown, or invalid
- Service output format: "name (area)\n" with one device per line
- Service can be used in automations with response_variable to get information about devices without battery info
- Event `battery_devices_monitor_battery_unavailable` (already exists from v1.7.0) can be used alongside this service for automation
- New sensor attribute `devices_without_battery_info_status` that shows "OK" when no devices have unavailable battery info, or "Problem" when one or more devices have unavailable battery info

## [1.7.2] - 2026-02-12

### Fixed
- Battery Devices Monitor device itself is no longer incorrectly included in `devices_without_battery_info` attribute. The previous fix in v1.7.1 only excluded entities from the integration, but the device itself (created by the integration) was still being picked up. Now devices belonging to the battery_devices_monitor integration are properly excluded at the device registry level.

## [1.7.1] - 2026-02-12

### Fixed
- Battery Devices Monitor sensor itself is no longer incorrectly included in `devices_without_battery_info` attribute. The sensor was being flagged because its entity_id contains "battery", triggering the heuristic detection logic. Now all entities from the battery_devices_monitor domain are properly excluded from monitoring.

## [1.7.0] - 2026-02-11

### Added
- New sensor attribute `devices_without_battery_info` that lists devices with battery but whose value cannot be obtained (unavailable, unknown, or invalid)
- New event `battery_devices_monitor_battery_unavailable` fired when a device's battery value becomes unavailable
- Event includes `entity_id` and `name` (with area if available) for use in automations
- Devices without battery info are now included in `total_monitored_devices` count
- Format follows same structure as excluded_devices: each entry contains `name` and `area` fields

## [1.6.0] - 2026-02-10

### Added
- New service `get_low_battery_devices` that returns a formatted list of devices below the battery threshold
- Service output format: "name (area) - battery_level%\n" with rounded battery_level values
- Service can be used in automations to get device information as an output variable

## [1.5.4] - 2026-02-09

### Fixed
- AttributeError when sorting devices with None area values in sensor attributes - now properly handles devices without assigned areas
- AttributeError when sorting devices with None area values in config flow - now properly handles devices without assigned areas in device selection

## [1.5.3] - 2026-02-08

### Fixed
- Case-insensitive sorting for `excluded_devices` list to ensure proper alphabetical order (e.g., "iPhone" now correctly appears before "MacBook Pro")
- Case-insensitive sorting for device selection list in configuration flow to ensure proper alphabetical order
- Case-insensitive sorting for `devices_above_threshold` and `devices_below_threshold` lists

## [1.5.2] - 2026-02-08

### Changed
- Sensor attribute `total_devices` renamed to `total_monitored_devices` for clarity
- `excluded_devices` list is now sorted alphabetically by friendly name (A-Z), then by area (A-Z)
- `devices_above_threshold` and `devices_below_threshold` lists are now sorted by battery_level (ascending), then by friendly name (A-Z), then by area (A-Z)
- Device selection list in configuration flow (step 2) is now sorted by friendly name (A-Z), then by area (A-Z)

## [1.5.0] - 2026-02-04

### Added
- `excluded_devices` sensor attribute that lists excluded devices with their names and areas
- `area` field added to all device list attributes for consistency

### Changed
- Device attribute structure now consistently includes separate `name` and `area` fields
- `devices_below_threshold` entries now include: `name` (device name only), `area` (area name), and `battery_level`
- `devices_above_threshold` entries now include: `name` (device name only), `area` (area name), and `battery_level`
- `excluded_devices` entries include: `name` (device name only) and `area` (area name)
- Device names in attributes no longer include area in parentheses format - area is provided as separate field

### Fixed
- Error 500 when reconfiguring integration due to incorrect area registry access

## [1.4.0] - 2026-02-04

### Fixed
- Configuration flow 500 Internal Server Error when reconfiguring the integration
- Exclusion list now uses the same device names as sensor attributes (from device registry)
- All monitored devices now appear in the exclusion list (including Robovac, PIR sensors, etc.)

### Added
- Area information in sensor attributes for easier device identification
- Area information in device exclusion list (displayed as "Device Name (Area)")
- Shared utility module (`utils.py`) for consistent battery device detection across the integration

### Changed
- Refactored battery device detection logic into shared utilities
- Config flow and sensor now use the same device identification method
- Device display names now include area information when available (format: "Device Name (Area)")

## [1.3.0] - 2026-02-04

### Fixed
- Duplicate device entries: devices with battery entities are now properly deduplicated using device registry
- Device names: now using device name from device registry instead of battery entity's friendly name
- Multiple battery entities per device: when a device has multiple battery entities, the highest battery level is used

### Changed
- Integration now uses Home Assistant's device and entity registries to properly associate battery entities with their parent devices
- Device deduplication logic ensures each physical device is only listed once in the monitoring list

## [1.2.0] - 2026-02-04

### Added
- Heuristic method to identify battery-powered devices by entity ID
- Support for battery entities that have "battery" in their entity_id (case-insensitive)
- Battery level validation (0-100 range) for heuristically detected devices
- Helper function `_is_battery_device()` in config_flow to reduce code duplication

### Changed
- Enhanced device discovery to detect entities like `sensor.device_battery` where the state represents the battery level
- Improved config flow to include heuristically detected battery devices in device selection

### Fixed
- Missing battery devices that don't have battery attributes but have "battery" in their entity_id

## [1.1.0] - 2026-02-03

### Added
- Two-step initial configuration flow: configure threshold first, then optionally select devices to exclude from a filtered list
- Device registration support to allow the sensor to be assigned to an area in Home Assistant
- Multi-attribute battery detection: now checks `battery_level`, `battery`, and `Battery` attributes to discover more devices (especially Zigbee devices)

### Changed
- Battery threshold field changed from optional to required in configuration
- Battery threshold input changed from slider to number box for better control
- Battery threshold validation range updated from 1-100% to 0-100%
- Configuration UI now shows excluded device selection as second step during initial setup with filtered battery device list
- Improved device discovery to detect 20+ battery-powered devices instead of only 5

### Fixed
- Missing Zigbee and other battery devices that use alternate attribute names (`battery` instead of `battery_level`)

## [1.0.0] - 2026-02-03

### Added
- Initial release of Battery Devices Monitor integration
- Automatic discovery of all devices with battery levels
- Configurable battery threshold via UI (default: 20%)
- Device exclusion feature - select specific devices to exclude from monitoring
- Single sensor showing overall battery status ("OK" or "Problem")
- Two attributes showing devices above and below threshold as lists
- Events fired when devices go below threshold (`battery_devices_monitor_low_battery`)
- Multi-language support (English and Spanish)
- Full compliance with hassfest, ruff, and mypy
- Comprehensive documentation and examples
- HACS compatibility

### Changed
- Attributes `devices_below_threshold` and `devices_above_threshold` now include both device name and battery level as dictionaries instead of just device names
- Updated README with new attribute structure and improved automation examples

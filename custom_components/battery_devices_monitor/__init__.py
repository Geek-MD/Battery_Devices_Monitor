"""The Battery Devices Monitor integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.typing import ConfigType
import probatio as vol

from .const import (
    ATTR_DEVICES_BELOW_THRESHOLD,
    ATTR_DEVICES_WITHOUT_BATTERY_INFO,
    DOMAIN,
    SERVICE_GET_DEVICES_WITHOUT_BATTERY_INFO,
    SERVICE_GET_LOW_BATTERY_DEVICES,
    SERVICE_RESCAN_BATTERY_DEVICES,
)
from .coordinator import BatteryMonitorCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant, State

type BatteryMonitorConfigEntry = ConfigEntry[BatteryMonitorCoordinator]

PLATFORMS: list[Platform] = [
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SENSOR,
]
_ENTITY_SERVICE_SCHEMA = vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_id})


def _monitor_state(hass: HomeAssistant, call: ServiceCall) -> State:
    """Return and validate the monitor sensor selected by an action call."""
    entity_id = call.data[ATTR_ENTITY_ID]
    state = hass.states.get(entity_id)
    if state is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entity_not_found",
            translation_placeholders={"entity_id": entity_id},
        )
    return state


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Register integration actions independently of config entries."""

    async def get_low_battery_devices(call: ServiceCall) -> ServiceResponse:
        """Return a formatted list of devices below the threshold."""
        devices = _monitor_state(hass, call).attributes.get(
            ATTR_DEVICES_BELOW_THRESHOLD, []
        )
        output = []
        for device in devices:
            name = device.get("name", "Unknown")
            area = device.get("area")
            level = round(device.get("battery_level", 0))
            label = f"{name} ({area})" if area else name
            output.append(f"{label} - {level}%")
        return {"result": "\n".join(output)}

    async def get_devices_without_battery_info(
        call: ServiceCall,
    ) -> ServiceResponse:
        """Return a formatted list of devices without a percentage."""
        devices = _monitor_state(hass, call).attributes.get(
            ATTR_DEVICES_WITHOUT_BATTERY_INFO, []
        )
        output = []
        for device in devices:
            name = device.get("name", "Unknown")
            area = device.get("area")
            output.append(f"{name} ({area})" if area else name)
        return {"result": "\n".join(output)}

    async def rescan_battery_devices(_call: ServiceCall) -> None:
        """Force all loaded entries to discover battery sources again."""
        entries = [
            entry
            for entry in hass.config_entries.async_entries(DOMAIN)
            if entry.state is ConfigEntryState.LOADED
        ]
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_configured",
            )
        for entry in entries:
            await entry.runtime_data.async_rescan()

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_LOW_BATTERY_DEVICES,
        get_low_battery_devices,
        schema=_ENTITY_SERVICE_SCHEMA,  # type: ignore[arg-type]
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_DEVICES_WITHOUT_BATTERY_INFO,
        get_devices_without_battery_info,
        schema=_ENTITY_SERVICE_SCHEMA,  # type: ignore[arg-type]
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RESCAN_BATTERY_DEVICES,
        rescan_battery_devices,
    )
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: BatteryMonitorConfigEntry
) -> bool:
    """Set up Battery Devices Monitor from a config entry."""
    coordinator = BatteryMonitorCoordinator(hass, entry)
    await coordinator.async_initialize_tracking()
    # Subscribe before the initial scan: sources created while tracking storage
    # is being written must not be missed. Our own registry writes are filtered.
    coordinator.async_start()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    _remove_legacy_tracking_registry_entries(hass, entry, coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


def _remove_legacy_tracking_registry_entries(
    hass: HomeAssistant,
    entry: BatteryMonitorConfigEntry,
    coordinator: BatteryMonitorCoordinator | None = None,
) -> None:
    """Remove obsolete entities and every device incorrectly claimed by us.

    Entity registry records are retained when a platform is removed.  Removing
    the obsolete records here also removes the config-entry association which
    v2.1.1/2.1.2 added to source devices by returning their identifiers in
    ``DeviceInfo``. Only the integration's own monitor device is retained.
    """
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    active_tracking_unique_ids = (
        {
            unique_id
            for tracking_id in coordinator.active_tracking_ids
            for unique_id in (
                f"{DOMAIN}_{tracking_id}_battery_age",
                f"{DOMAIN}_{tracking_id}_reset_battery_age",
                f"{DOMAIN}_{tracking_id}_battery_type_select",
                f"{DOMAIN}_{tracking_id}_battery_quantity",
            )
        }
        if coordinator
        else None
    )
    tracking_suffixes = (
        "_battery_age",
        "_reset_battery_age",
        "_battery_type_select",
        "_battery_quantity",
        "_battery_number",
    )
    for entity in list(
        er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    ):
        if (
            entity.domain == Platform.SELECT
            and entity.unique_id.startswith(f"{DOMAIN}_")
            and entity.unique_id.endswith("_battery_number")
        ):
            migrated_unique_id = (
                f"{entity.unique_id[: -len('_battery_number')]}_battery_quantity"
            )
            if (
                entity_registry.async_get_entity_id(
                    Platform.SELECT, DOMAIN, migrated_unique_id
                )
                is None
            ):
                entity = entity_registry.async_update_entity(
                    entity.entity_id,
                    new_unique_id=migrated_unique_id,
                    translation_key="battery_quantity",
                )
        if entity.domain == Platform.TEXT:
            entity_registry.async_remove(entity.entity_id)
        elif (
            active_tracking_unique_ids is not None
            and entity.unique_id.startswith(f"{DOMAIN}_")
            and entity.unique_id.endswith(tracking_suffixes)
            and entity.unique_id not in active_tracking_unique_ids
        ):
            entity_registry.async_remove(entity.entity_id)

    monitor_identifier = (DOMAIN, entry.entry_id)
    for device in list(
        dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    ):
        if monitor_identifier in device.identifiers:
            continue
        if any(domain == DOMAIN for domain, _identifier in device.identifiers):
            device_registry.async_remove_device(device.id)
            continue

        # Do not delete a real device owned by another integration. Merely
        # detach Battery Devices Monitor; the tracking entities are assigned
        # directly to this device after their platform setup.
        device_registry.async_update_device(
            device.id, remove_config_entry_id=entry.entry_id
        )


async def async_unload_entry(
    hass: HomeAssistant, entry: BatteryMonitorConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_reload_entry(
    hass: HomeAssistant, entry: BatteryMonitorConfigEntry
) -> None:
    """Reload a config entry after its options change."""
    await hass.config_entries.async_reload(entry.entry_id)

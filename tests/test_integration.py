"""End-to-end tests inside Home Assistant."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.components import persistent_notification
from homeassistant.const import ATTR_ENTITY_ID, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.battery_devices_monitor.const import (
    ATTR_DEVICES_ABOVE_THRESHOLD,
    ATTR_DEVICES_BELOW_THRESHOLD,
    ATTR_TOTAL_MONITORED_DEVICES,
    CONF_BATTERY_THRESHOLD,
    CONF_EXCLUDED_DEVICES,
    DOMAIN,
    EVENT_BATTERY_LOW,
)
from custom_components.battery_devices_monitor.utils import discover_battery_devices


async def test_setup_deduplication_and_reactive_update(
    hass: HomeAssistant,
    enable_custom_integrations: None,
    hass_storage: dict[str, Any],
) -> None:
    """Set up, deduplicate, persist tracking, and react to changes."""
    area_registry = ar.async_get(hass)
    area = area_registry.async_create("Entrance")

    august_entry = MockConfigEntry(domain="august")
    august_entry.add_to_hass(hass)
    legrand_entry = MockConfigEntry(domain="legrand")
    legrand_entry.add_to_hass(hass)

    device_registry = dr.async_get(hass)
    august_device = device_registry.async_get_or_create(
        config_entry_id=august_entry.entry_id,
        identifiers={("august", "LOCK-12345")},
        name="Front door lock",
    )
    legrand_device = device_registry.async_get_or_create(
        config_entry_id=legrand_entry.entry_id,
        identifiers={("legrand", "LOCK-12345")},
        name="Front door lock",
    )
    device_registry.async_update_device(august_device.id, area_id=area.id)
    device_registry.async_update_device(legrand_device.id, area_id=area.id)

    entity_registry = er.async_get(hass)
    entity_registry.async_get_or_create(
        "sensor",
        "august",
        "august-lock-battery",
        suggested_object_id="front_door_lock_battery",
        device_id=august_device.id,
    )
    entity_registry.async_get_or_create(
        "binary_sensor",
        "legrand",
        "legrand-lock-battery-low",
        suggested_object_id="front_door_lock_battery_low",
        device_id=legrand_device.id,
    )
    hass.states.async_set(
        "sensor.front_door_lock_battery",
        "64",
        {
            "device_class": "battery",
            "unit_of_measurement": PERCENTAGE,
            "friendly_name": "August battery",
            "battery_type": "CR123A",
            "battery_count": 2,
        },
    )
    hass.states.async_set(
        "binary_sensor.front_door_lock_battery_low",
        "off",
        {"device_class": "battery", "friendly_name": "August battery low"},
    )

    plug_entry = MockConfigEntry(domain="example_plug")
    plug_entry.add_to_hass(hass)
    plug_device = device_registry.async_get_or_create(
        config_entry_id=plug_entry.entry_id,
        identifiers={("example_plug", "PLUG-1")},
        name="Mains plug",
    )
    entity_registry.async_get_or_create(
        "sensor",
        "example_plug",
        "plug-battery",
        suggested_object_id="mains_plug_battery",
        device_id=plug_device.id,
    )
    entity_registry.async_get_or_create(
        "sensor",
        "example_plug",
        "plug-info",
        suggested_object_id="mains_plug_info",
        device_id=plug_device.id,
    )
    hass.states.async_set(
        "sensor.mains_plug_battery",
        "100",
        {"device_class": "battery", "unit_of_measurement": PERCENTAGE},
    )
    hass.states.async_set(
        "sensor.mains_plug_info",
        "online",
        {"power_source": "Mains (single phase)"},
    )

    events = []
    hass.bus.async_listen(EVENT_BATTERY_LOW, events.append)
    monitor_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=DOMAIN,
        options={CONF_BATTERY_THRESHOLD: 20, CONF_EXCLUDED_DEVICES: []},
    )
    monitor_entry.add_to_hass(hass)

    legacy_device = device_registry.async_get_or_create(
        config_entry_id=monitor_entry.entry_id,
        identifiers={(DOMAIN, "legacy-tracking-id")},
        name="Ring battery tracking",
    )
    legacy_text = entity_registry.async_get_or_create(
        "text",
        DOMAIN,
        f"{DOMAIN}_legacy-tracking-id_battery_type",
        config_entry=monitor_entry,
        device_id=legacy_device.id,
    )
    stale_tracking_entity = entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{DOMAIN}_obsolete-tracking-id_battery_age",
        config_entry=monitor_entry,
        device_id=legacy_device.id,
    )
    assert await hass.config_entries.async_setup(monitor_entry.entry_id)
    await hass.async_block_till_done()

    assert device_registry.async_get(legacy_device.id) is None
    assert entity_registry.async_get(legacy_text.entity_id) is None
    assert entity_registry.async_get(stale_tracking_entity.entity_id) is None
    state = hass.states.get("sensor.battery_monitor_status")
    assert state is not None
    assert state.state == "OK"
    assert state.attributes[ATTR_DEVICES_ABOVE_THRESHOLD] == [
        {"name": "Front door lock", "area": "Entrance", "battery_level": 64}
    ]
    assert state.attributes[ATTR_DEVICES_BELOW_THRESHOLD] == []
    assert events == []

    coordinator = monitor_entry.runtime_data
    assert len(coordinator.active_tracking_ids) == 1
    lock_tracking_id = coordinator.active_tracking_ids[0]
    age_entity_id = entity_registry.async_get_entity_id(
        "sensor", DOMAIN, f"{DOMAIN}_{lock_tracking_id}_battery_age"
    )
    reset_entity_id = entity_registry.async_get_entity_id(
        "button", DOMAIN, f"{DOMAIN}_{lock_tracking_id}_reset_battery_age"
    )
    type_select_entity_id = entity_registry.async_get_entity_id(
        "select", DOMAIN, f"{DOMAIN}_{lock_tracking_id}_battery_type_select"
    )
    quantity_select_entity_id = entity_registry.async_get_entity_id(
        "select", DOMAIN, f"{DOMAIN}_{lock_tracking_id}_battery_quantity"
    )
    assert age_entity_id is not None
    assert reset_entity_id is not None
    assert type_select_entity_id is not None
    assert quantity_select_entity_id is not None
    assert entity_registry.async_get(age_entity_id).device_id == august_device.id
    assert entity_registry.async_get(reset_entity_id).device_id == august_device.id
    assert (
        entity_registry.async_get(type_select_entity_id).device_id == august_device.id
    )
    assert (
        entity_registry.async_get(quantity_select_entity_id).device_id
        == august_device.id
    )
    initial_change = datetime.fromisoformat(hass.states.get(age_entity_id).state)
    assert datetime.now(UTC) - initial_change < timedelta(minutes=1)
    assert hass.states.get(type_select_entity_id).state == "CR123A"
    assert hass.states.get(quantity_select_entity_id).state == "2"
    assert (
        hass.states.get(quantity_select_entity_id).attributes["friendly_name"]
        == "Front door lock Battery quantity"
    )
    assert "2x AA" not in hass.states.get(type_select_entity_id).attributes["options"]

    monitored_entity_ids = (
        "sensor.battery_monitor_status",
        age_entity_id,
        reset_entity_id,
        type_select_entity_id,
        quantity_select_entity_id,
    )
    last_reports = {
        entity_id: hass.states.get(entity_id).last_reported
        for entity_id in monitored_entity_ids
    }
    with patch(
        "custom_components.battery_devices_monitor.coordinator.discover_battery_devices",
        wraps=discover_battery_devices,
    ) as discover:
        for index in range(20):
            entity_registry.async_update_entity(
                "sensor.front_door_lock_battery", name=f"Battery {index}"
            )
        discover.assert_not_called()
        await hass.async_block_till_done()
        discover.assert_awaited_once()

    # Direct metadata updates also notify the coordinator's listeners.
    coordinator.async_update_listeners()
    assert {
        entity_id: hass.states.get(entity_id).last_reported
        for entity_id in monitored_entity_ids
    } == last_reports

    await hass.services.async_call(
        "select",
        "select_option",
        {ATTR_ENTITY_ID: type_select_entity_id, "option": "AA"},
        blocking=True,
    )
    assert hass.states.get(type_select_entity_id).state == "AA"
    assert {
        entity_id: hass.states.get(entity_id).last_reported
        for entity_id in monitored_entity_ids
        if entity_id != type_select_entity_id
    } == {
        entity_id: reported
        for entity_id, reported in last_reports.items()
        if entity_id != type_select_entity_id
    }

    # All requested coin-cell formats must be available for manual selection,
    # even when the source integration reports a different battery type.
    for battery_type in ("CR2450", "CR2477", "CR3032"):
        assert (
            battery_type in hass.states.get(type_select_entity_id).attributes["options"]
        )
        await hass.services.async_call(
            "select",
            "select_option",
            {ATTR_ENTITY_ID: type_select_entity_id, "option": battery_type},
            blocking=True,
        )
        assert hass.states.get(type_select_entity_id).state == battery_type

    await hass.services.async_call(
        "select",
        "select_option",
        {ATTR_ENTITY_ID: quantity_select_entity_id, "option": "3"},
        blocking=True,
    )
    assert hass.states.get(quantity_select_entity_id).state == "3"

    coordinator._tracking_records[lock_tracking_id]["installed_at"] = (  # noqa: SLF001
        datetime.now(UTC) - timedelta(days=7)
    ).isoformat()
    coordinator.async_update_listeners()
    await hass.async_block_till_done()
    last_change = datetime.fromisoformat(hass.states.get(age_entity_id).state)
    assert timedelta(days=6, hours=23) < datetime.now(UTC) - last_change

    await hass.services.async_call(
        "button",
        "press",
        {ATTR_ENTITY_ID: reset_entity_id},
        blocking=True,
    )
    reset_change = datetime.fromisoformat(hass.states.get(age_entity_id).state)
    assert datetime.now(UTC) - reset_change < timedelta(minutes=1)

    ring_entry = MockConfigEntry(domain="ring")
    ring_entry.add_to_hass(hass)
    ring_device = device_registry.async_get_or_create(
        config_entry_id=ring_entry.entry_id,
        identifiers={("ring", "CAMERA-98765")},
        name="Garden camera",
    )
    entity_registry.async_get_or_create(
        "sensor",
        "ring",
        "garden-camera-battery",
        suggested_object_id="garden_camera_battery",
        device_id=ring_device.id,
    )
    hass.states.async_set(
        "sensor.garden_camera_battery",
        "90",
        {"device_class": "battery", "unit_of_measurement": PERCENTAGE},
    )
    await hass.async_block_till_done()

    state = hass.states.get("sensor.battery_monitor_status")
    assert state is not None
    assert state.attributes[ATTR_TOTAL_MONITORED_DEVICES] == 2
    assert len(coordinator.active_tracking_ids) == 2
    ring_tracking_id = next(
        tracking_id
        for tracking_id in coordinator.active_tracking_ids
        if coordinator.device_for_tracking_id(tracking_id)["name"] == "Garden camera"
    )
    assert (
        entity_registry.async_get_entity_id(
            "sensor", DOMAIN, f"{DOMAIN}_{ring_tracking_id}_battery_age"
        )
        is not None
    )

    hass.states.async_set(
        "sensor.front_door_lock_battery",
        "10",
        {
            "device_class": "battery",
            "unit_of_measurement": PERCENTAGE,
            "friendly_name": "August battery",
        },
    )
    await hass.async_block_till_done()

    state = hass.states.get("sensor.battery_monitor_status")
    assert state is not None
    assert state.state == "Problem"
    assert state.attributes[ATTR_DEVICES_BELOW_THRESHOLD][0]["battery_level"] == 10
    assert len(events) == 1

    notification_updates = []
    persistent_notification.async_register_callback(
        hass,
        lambda update_type, notifications: notification_updates.append(
            (update_type, notifications)
        ),
    )
    # The deduplicated battery has August and Legrand registry devices. The
    # notification must follow the button's actual association, even when it
    # differs from the source device selected during discovery.
    entity_registry.async_update_entity(reset_entity_id, device_id=legrand_device.id)
    await hass.async_block_till_done()
    assert entity_registry.async_get(reset_entity_id).device_id == legrand_device.id
    hass.states.async_set(
        "sensor.front_door_lock_battery",
        "60",
        {
            "device_class": "battery",
            "unit_of_measurement": PERCENTAGE,
            "friendly_name": "August battery",
        },
    )
    await hass.async_block_till_done()
    assert notification_updates == []

    hass.states.async_set(
        "sensor.front_door_lock_battery",
        "10",
        {
            "device_class": "battery",
            "unit_of_measurement": PERCENTAGE,
            "friendly_name": "August battery",
        },
    )
    await hass.async_block_till_done()
    hass.states.async_set(
        "sensor.front_door_lock_battery",
        "unavailable",
        {
            "device_class": "battery",
            "unit_of_measurement": PERCENTAGE,
            "friendly_name": "August battery",
        },
    )
    await hass.async_block_till_done()
    hass.states.async_set(
        "sensor.front_door_lock_battery",
        "61",
        {
            "device_class": "battery",
            "unit_of_measurement": PERCENTAGE,
            "friendly_name": "August battery",
        },
    )
    await hass.async_block_till_done()

    update_type, notifications = notification_updates[-1]
    assert update_type is persistent_notification.UpdateType.ADDED
    notification = next(iter(notifications.values()))
    assert "increased from 10% to 61%" in notification["message"]
    assert f"/config/devices/device/{legrand_device.id}" in notification["message"]
    assert f"/config/entities/entity/{reset_entity_id}" not in notification["message"]

    await hass.services.async_call(
        "button",
        "press",
        {ATTR_ENTITY_ID: reset_entity_id},
        blocking=True,
    )
    update_type, notifications = notification_updates[-1]
    assert update_type is persistent_notification.UpdateType.REMOVED
    assert f"{DOMAIN}_possible_battery_replacement_{lock_tracking_id}" in notifications

    hass.states.async_remove("sensor.front_door_lock_battery")
    hass.states.async_remove("binary_sensor.front_door_lock_battery_low")
    await hass.async_block_till_done()
    assert coordinator.device_for_tracking_id(lock_tracking_id) is None
    assert hass.states.get(age_entity_id).state != "unavailable"
    assert hass.states.get(reset_entity_id).state != "unavailable"
    assert hass.states.get(type_select_entity_id).state != "unavailable"
    assert hass.states.get(quantity_select_entity_id).state != "unavailable"

    hass.states.async_set(
        "sensor.front_door_lock_battery",
        "61",
        {
            "device_class": "battery",
            "unit_of_measurement": PERCENTAGE,
            "friendly_name": "August battery",
        },
    )
    await hass.async_block_till_done()

    entity_registry.async_update_entity(
        quantity_select_entity_id,
        new_unique_id=f"{DOMAIN}_{lock_tracking_id}_battery_number",
        translation_key="battery_number",
    )
    assert await hass.config_entries.async_reload(monitor_entry.entry_id)
    await hass.async_block_till_done()
    reloaded_coordinator = monitor_entry.runtime_data
    assert lock_tracking_id in reloaded_coordinator.active_tracking_ids
    assert hass.states.get(type_select_entity_id).state == "CR3032"
    migrated_quantity = entity_registry.async_get(quantity_select_entity_id)
    assert migrated_quantity is not None
    assert (
        migrated_quantity.unique_id == f"{DOMAIN}_{lock_tracking_id}_battery_quantity"
    )
    assert migrated_quantity.translation_key == "battery_quantity"
    assert hass.states.get(quantity_select_entity_id).state == "3"
    reloaded_change = datetime.fromisoformat(hass.states.get(age_entity_id).state)
    assert datetime.now(UTC) - reloaded_change < timedelta(minutes=1)

    # An exclusion saved as a legacy source entity ID applies to the same device.
    source_entity_id = "sensor.front_door_lock_battery"
    battery_attributes = {
        "device_class": "battery",
        "unit_of_measurement": PERCENTAGE,
        "friendly_name": "August battery",
    }
    hass.states.async_set(source_entity_id, "10", battery_attributes)
    await hass.async_block_till_done()
    hass.states.async_set(source_entity_id, "100", battery_attributes)
    await hass.async_block_till_done()
    assert notification_updates[-1][0] is persistent_notification.UpdateType.ADDED

    hass.config_entries.async_update_entry(
        monitor_entry,
        options={**monitor_entry.options, CONF_EXCLUDED_DEVICES: [source_entity_id]},
    )
    await hass.async_block_till_done()
    update_type, notifications = notification_updates[-1]
    assert update_type is persistent_notification.UpdateType.REMOVED
    assert f"{DOMAIN}_possible_battery_replacement_{lock_tracking_id}" in notifications

    notification_updates.clear()
    hass.states.async_set(source_entity_id, "10", battery_attributes)
    await hass.async_block_till_done()
    hass.states.async_set(source_entity_id, "100", battery_attributes)
    await hass.async_block_till_done()
    assert notification_updates == []
    for entity_id in (
        reset_entity_id,
        type_select_entity_id,
        quantity_select_entity_id,
        age_entity_id,
    ):
        assert entity_registry.async_get(entity_id) is None
        assert hass.states.get(entity_id) is None

    hass.config_entries.async_update_entry(
        monitor_entry,
        options={**monitor_entry.options, CONF_EXCLUDED_DEVICES: []},
    )
    await hass.async_block_till_done()
    assert hass.states.get(reset_entity_id).state != "unavailable"
    assert hass.states.get(type_select_entity_id).state == "CR3032"
    assert hass.states.get(quantity_select_entity_id).state == "3"
    assert (
        datetime.fromisoformat(hass.states.get(age_entity_id).state) == reloaded_change
    )

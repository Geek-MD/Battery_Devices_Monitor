"""Tests for battery source classification and deduplication."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_UNIT_OF_MEASUREMENT, PERCENTAGE
from homeassistant.core import State

from custom_components.battery_devices_monitor.utils import (
    BatterySource,
    _declares_mains_power,
    _zigbee_info,
    deduplicate_sources,
    get_battery_level,
    has_battery_but_unavailable,
    has_battery_attribute,
)


@pytest.mark.parametrize(
    "attributes",
    [
        {"battery_powered": False},
        {"battery_powered": "no"},
        {"power_source": "Mains (single phase)"},
        {"power_supply": "AC"},
        {"power_type": "wired"},
    ],
)
def test_explicit_mains_power_metadata_is_excluded(attributes: dict[str, Any]) -> None:
    """Explicit non-battery power metadata must prevent false discovery."""
    assert _declares_mains_power(State("sensor.plug_battery", "100", attributes))


def test_battery_power_metadata_is_not_excluded() -> None:
    """Battery-powered metadata remains eligible for discovery."""
    assert not _declares_mains_power(
        State("sensor.remote_battery", "100", {"power_source": "battery"})
    )


def test_zigbee_info_uses_single_config_entry_id() -> None:
    """The device's singular config entry identifies its integration."""
    config_entries = Mock()
    config_entries.async_get_entry.return_value = SimpleNamespace(domain="zha")
    hass = SimpleNamespace(config_entries=config_entries)
    device_entry = SimpleNamespace(identifiers=set(), config_entry_id="zha-entry")

    assert _zigbee_info(hass, device_entry) == (True, None)
    config_entries.async_get_entry.assert_called_once_with("zha-entry")


def _source(
    entity_id: str,
    *,
    device_id: str,
    integration: str,
    level: float | None,
    priority: int,
    name: str = "Front door lock",
    area: str | None = "Entrance",
    hardware_keys: frozenset[str] = frozenset(),
) -> BatterySource:
    """Create a battery source for a deduplication test."""
    return BatterySource(
        entity_id=entity_id,
        device_id=device_id,
        name=name,
        area=area,
        integration=integration,
        level=level,
        priority=priority,
        is_zigbee=False,
        zigbee_identifier=None,
        hardware_keys=hardware_keys,
    )


def test_percentage_wins_over_low_entity_on_same_device() -> None:
    """A percentage source must replace a low/normal duplicate."""
    devices = deduplicate_sources(
        [
            _source(
                "binary_sensor.august_battery_low",
                device_id="lock",
                integration="legrand",
                level=None,
                priority=10,
            ),
            _source(
                "sensor.august_battery",
                device_id="lock",
                integration="august",
                level=64,
                priority=500,
            ),
        ]
    )

    assert list(devices) == ["lock"]
    assert devices["lock"]["battery_level"] == 64
    assert devices["lock"]["entity_id"] == "sensor.august_battery"
    assert devices["lock"]["source_entity_ids"] == [
        "binary_sensor.august_battery_low",
        "sensor.august_battery",
    ]


def test_battery_type_and_device_identity_are_preserved() -> None:
    """Deduplicated data exposes metadata needed by tracking entities."""
    source = _source(
        "sensor.lock_battery",
        device_id="lock",
        integration="august",
        level=64,
        priority=500,
    )
    source = replace(
        source,
        battery_type="CR123A",
        battery_number=2,
        device_identifiers=frozenset({("august", "LOCK-1")}),
    )

    device = deduplicate_sources([source])["lock"]

    assert device["battery_type"] == "CR123A"
    assert device["battery_number"] == 2
    assert device["device_identifiers"] == {("august", "LOCK-1")}


def test_shared_hardware_identifier_merges_cross_integration_devices() -> None:
    """Different registry devices sharing hardware identity are one device."""
    hardware_key = frozenset({"identifier:aabbccddeeff"})
    devices = deduplicate_sources(
        [
            _source(
                "sensor.ring_battery",
                device_id="ring-device",
                integration="ring",
                level=71,
                priority=500,
                hardware_keys=hardware_key,
            ),
            _source(
                "sensor.ring_mqtt_battery",
                device_id="mqtt-device",
                integration="mqtt",
                level=69,
                priority=500,
                hardware_keys=hardware_key,
            ),
        ]
    )

    assert len(devices) == 1
    assert next(iter(devices.values()))["battery_level"] == 69
    assert next(iter(devices.values()))["source_integrations"] == ["mqtt", "ring"]


def test_exact_name_and_area_merge_unambiguous_integrations() -> None:
    """Exact name+area can join devices exposed by different integrations."""
    devices = deduplicate_sources(
        [
            _source(
                "sensor.august_battery",
                device_id="august-device",
                integration="august",
                level=55,
                priority=500,
            ),
            _source(
                "sensor.legrand_lock_battery",
                device_id="legrand-device",
                integration="legrand",
                level=55,
                priority=500,
            ),
        ]
    )

    assert len(devices) == 1


def test_same_integration_devices_are_not_merged_by_label() -> None:
    """Weak matching must not combine ambiguous devices from one integration."""
    devices = deduplicate_sources(
        [
            _source(
                "sensor.camera_one_battery",
                device_id="camera-one",
                integration="ring",
                level=80,
                priority=500,
            ),
            _source(
                "sensor.camera_two_battery",
                device_id="camera-two",
                integration="ring",
                level=75,
                priority=500,
            ),
        ]
    )

    assert len(devices) == 2


def test_higher_quality_source_wins_before_lower_value() -> None:
    """Source semantics take priority over an arbitrary lower numeric value."""
    devices = deduplicate_sources(
        [
            _source(
                "sensor.lock_battery_attribute",
                device_id="lock",
                integration="mqtt",
                level=5,
                priority=150,
            ),
            _source(
                "sensor.lock_battery",
                device_id="lock",
                integration="august",
                level=40,
                priority=500,
            ),
        ]
    )

    assert devices["lock"]["battery_level"] == 40


@pytest.mark.parametrize(
    "value", [False, True, -1, 101, float("inf"), float("nan"), "invalid"]
)
def test_invalid_percentages_are_rejected(value: Any) -> None:
    """Out-of-range and non-finite readings must not become battery levels."""
    state = State(
        "sensor.lock_battery",
        value,
        {
            ATTR_DEVICE_CLASS: "battery",
            ATTR_UNIT_OF_MEASUREMENT: PERCENTAGE,
        },
    )

    assert get_battery_level(state) is None
    assert has_battery_but_unavailable(state)


def test_numeric_low_flag_is_not_treated_as_one_percent() -> None:
    """A numeric battery_low flag is status information, not a percentage."""
    state = State("sensor.lock_battery_low", "1")

    assert get_battery_level(state) is None
    assert has_battery_but_unavailable(state)


def test_battery_sensor_percentage_is_accepted() -> None:
    """A standards-compliant battery sensor provides the preferred reading."""
    state = State(
        "sensor.lock_battery",
        "63",
        {
            ATTR_DEVICE_CLASS: "battery",
            ATTR_UNIT_OF_MEASUREMENT: PERCENTAGE,
        },
    )

    assert get_battery_level(state) == 63


@pytest.mark.parametrize(
    ("entity_id", "value", "device_class", "unit"),
    [
        ("sensor.battery_charge_power", "151", "power", "W"),
        ("sensor.battery_charge_power_average_last_30mins", "165.73", "power", "W"),
        ("sensor.enpal_battery_lade_entladeleistung", "151", "power", "W"),
        ("sensor.enpal_battery_busstrom", "0.2", "current", "A"),
        ("sensor.battery_day_charge_with_loss", "0.0", "energy", "kWh"),
        ("sensor.nokia_x20_battery_temperature", "19.5", "temperature", "°C"),
        ("sensor.nokia_x20_battery_cycle_count", "70", None, None),
        ("sensor.c20_pro_battery_state", "charging", None, None),
        ("input_number.battery_charge_loss_daily", "0.0", None, "kWh"),
        ("sensor.thermo_battery", "high", "enum", None),
        ("sensor.battery_voltage", "12", None, "V"),
        ("sensor.battery_health", "89", None, "%"),
        ("sensor.battery_type", "CR2032", None, None),
        ("sensor.battery_charging", "90", None, "%"),
    ],
)
def test_issue_55_non_battery_sensors_are_not_candidates(
    entity_id: str, value: str, device_class: str | None, unit: str | None
) -> None:
    """Reject non-level measurements even while unavailable."""
    attributes = {
        key: val
        for key, val in {
            ATTR_DEVICE_CLASS: device_class,
            ATTR_UNIT_OF_MEASUREMENT: unit,
        }.items()
        if val is not None
    }
    for reading in (value, "10", "90", "unavailable"):
        state = State(entity_id, reading, attributes)
        assert get_battery_level(state) is None
        assert not has_battery_attribute(state)
        assert not has_battery_but_unavailable(state)


@pytest.mark.parametrize(
    ("entity_id", "value", "attributes", "expected"),
    [
        ("sensor.phone_battery", "0", {}, 0),
        ("sensor.phone_battery", "1", {}, 1),
        ("sensor.room_battery_level_2", "75", {}, 75),
        ("sensor.battery_percentage_phone", "38", {}, 38),
        ("sensor.remote_battery", "45", {ATTR_UNIT_OF_MEASUREMENT: "%"}, 45),
        ("lock.front_door", "locked", {"battery_level": 38}, 38),
        ("climate.room", "heat", {"battery": 22}, 22),
        (
            "binary_sensor.remote_battery_low",
            "on",
            {ATTR_DEVICE_CLASS: "battery"},
            None,
        ),
        ("sensor.remote_battery_level", "unavailable", {}, None),
    ],
)
def test_legitimate_sources_remain_candidates(
    entity_id: str, value: str, attributes: dict[str, Any], expected: int | None
) -> None:
    """Retain battery semantics, percent readings, and explicit attributes."""
    state = State(entity_id, value, attributes)
    assert has_battery_attribute(state)
    assert get_battery_level(state) == expected


def test_battery_status_is_not_charging_state() -> None:
    """A generic charging status does not describe a low battery indicator."""
    assert not has_battery_attribute(State("sensor.phone_battery_status", "charging"))
    assert has_battery_but_unavailable(State("sensor.phone_battery_status", "low"))
    assert has_battery_but_unavailable(
        State("binary_sensor.remote_battery_low", "on", {"device_class": "problem"})
    )


@pytest.mark.parametrize(
    ("entity_id", "attributes"),
    [
        ("sensor.temperature_sensor_battery", {ATTR_UNIT_OF_MEASUREMENT: "%"}),
        ("sensor.temperature_sensor_battery_level_2", {}),
        ("sensor.power_meter_battery_percentage", {ATTR_UNIT_OF_MEASUREMENT: "%"}),
        ("sensor.energy_monitor_battery", {}),
        ("sensor.current_meter_battery_level", {}),
        ("sensor.health_tracker_battery", {ATTR_UNIT_OF_MEASUREMENT: "%"}),
        ("sensor.cycle_count_monitor_battery", {}),
        ("sensor.battery_temperature_sensor_battery", {}),
        ("sensor.battery_low_monitor_battery", {}),
        ("sensor.battery_status_monitor_battery", {}),
    ],
)
def test_auxiliary_words_in_device_prefix_do_not_hide_battery_levels(
    entity_id: str, attributes: dict[str, Any]
) -> None:
    """A device name may contain auxiliary terms or even another battery word."""
    assert get_battery_level(State(entity_id, "8", attributes)) == 8
    assert get_battery_level(State(entity_id, "0", attributes)) == 0
    assert has_battery_but_unavailable(State(entity_id, "unavailable", attributes))


@pytest.mark.parametrize(
    "entity_id",
    [
        "sensor.temperature_sensor_battery_temperature",
        "sensor.power_meter_battery_power",
        "sensor.energy_monitor_battery_energy",
        "sensor.remote_battery_health",
        "sensor.remote_battery_cycle_count",
        "sensor.remote_battery_charging",
        "sensor.remote_battery_low_temperature",
    ],
)
def test_auxiliary_words_in_measurement_suffix_still_rejected(entity_id: str) -> None:
    """A percentage unit cannot turn auxiliary measurements into battery levels."""
    for reading in ("8", "90", "unavailable"):
        state = State(entity_id, reading, {ATTR_UNIT_OF_MEASUREMENT: "%"})
        assert not has_battery_attribute(state)
        assert not has_battery_but_unavailable(state)


def test_prefixed_low_battery_flags_remain_status_only() -> None:
    """Distinguish low-battery indicators from percentage sensors."""
    for entity_id in (
        "binary_sensor.temperature_sensor_battery_low",
        "binary_sensor.power_meter_low_battery",
        "sensor.temperature_sensor_battery_status",
    ):
        state = State(entity_id, "1")
        assert has_battery_but_unavailable(state)
        assert get_battery_level(state) is None


def test_prefix_does_not_override_incompatible_unit_or_device_class() -> None:
    """A conventional name alone cannot override explicit measurement semantics."""
    for attrs in (
        {ATTR_UNIT_OF_MEASUREMENT: "°C"},
        {ATTR_DEVICE_CLASS: "temperature"},
    ):
        assert not has_battery_attribute(
            State("sensor.temperature_sensor_battery", "8", attrs)
        )

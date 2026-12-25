"""Sensor platform for Typhur devices."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from . import TyphurConfigEntry
from .util import (
    cooking_progress_percent,
    fahrenheit_tenths_to_celsius,
    timestamp_to_seconds,
)
from .coordinator import get_cmd_data, get_probes
from .entity import TyphurEntity

# Keys that may carry the cooking time at the device level, in minutes or seconds.
COOKING_TIME_KEYS = ("cookingTime", "cookTime", "elapsedTime", "cookingDuration")

# Keys that may carry the cook start/end timestamps (epoch seconds or ms).
START_TIME_KEYS = ("startTime", "cookStartTime", "cookingStartTime", "startTimestamp")
END_TIME_KEYS = (
    "endTime",
    "cookEndTime",
    "cookingEndTime",
    "endTimestamp",
    "expectEndTime",
)


@dataclass(frozen=True, kw_only=True)
class TyphurSensorEntityDescription(SensorEntityDescription):
    """Describes a Typhur device-level sensor."""

    value_fn: Callable[[dict[str, Any]], StateType]


def _first_cooking_time(device: dict[str, Any]) -> StateType:
    """Return elapsed cooking time in minutes from the device or its probes."""
    cmd_data = get_cmd_data(device)
    for key in COOKING_TIME_KEYS:
        value = cmd_data.get(key)
        if value is None:
            continue
        try:
            return round(float(value), 1)
        except (TypeError, ValueError):
            continue
    for probe in get_probes(device):
        for key in ("curCookSec", "totalCookSec"):
            value = probe.get(key)
            if value is None:
                continue
            try:
                return round(float(value) / 60.0, 1)
            except (TypeError, ValueError):
                continue
    return None


def _remaining_cooking_time(device: dict[str, Any]) -> StateType:
    """Return remaining cooking time in minutes from the probes or end time."""
    for probe in get_probes(device):
        value = probe.get("curRemainedSec")
        if value is None:
            continue
        try:
            return round(max(0.0, float(value)) / 60.0, 1)
        except (TypeError, ValueError):
            continue
    end = _first_timestamp(device, END_TIME_KEYS)
    if end is not None:
        return round(max(0.0, end - time.time()) / 60.0, 1)
    return None


def _cooking_state(device: dict[str, Any]) -> StateType:
    """Return the cooking state from the device or its first active probe."""
    state = get_cmd_data(device).get("cookingState")
    if state:
        return state
    for probe in get_probes(device):
        if probe.get("cookingState"):
            return probe.get("cookingState")
    return None


def _first_timestamp(device: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    """Return the first matching timestamp (epoch seconds) from cmdData or probes."""
    for key in keys:
        ts = timestamp_to_seconds(get_cmd_data(device).get(key))
        if ts is not None:
            return ts
    for probe in get_probes(device):
        for key in keys:
            ts = timestamp_to_seconds(probe.get(key))
            if ts is not None:
                return ts
    return None


def _cooking_progress(device: dict[str, Any]) -> StateType:
    """Return cooking progress in percent from the cook start/end times.

    Stays unknown until an end time is reported by the device.
    """
    start = _first_timestamp(device, START_TIME_KEYS)
    end = _first_timestamp(device, END_TIME_KEYS)
    return cooking_progress_percent(start, end, time.time())


def _target_temperature(device: dict[str, Any]) -> StateType:
    """Return the target temperature of the first probe with a setpoint, in Celsius."""
    for probe in get_probes(device):
        for set_param in probe.get("setParams") or []:
            if not isinstance(set_param, dict):
                continue
            target = fahrenheit_tenths_to_celsius(set_param.get("setTemperature"))
            if target is not None and set_param.get("setTemperature"):
                return target
    return None


def _ambient_temperature(device: dict[str, Any]) -> StateType:
    """Return the ambient (grill chamber) temperature in Celsius."""
    for probe in get_probes(device):
        temp = fahrenheit_tenths_to_celsius(probe.get("curAmbientTemperature"))
        if temp is not None:
            return temp
    return None


def _current_temperature(device: dict[str, Any]) -> StateType:
    """Return the average of all probe temperatures in Celsius."""
    temps = [
        t
        for probe in get_probes(device)
        if (t := fahrenheit_tenths_to_celsius(probe.get("curTemperature"))) is not None
    ]
    if not temps:
        return None
    return round(sum(temps) / len(temps), 1)


DEVICE_SENSORS: tuple[TyphurSensorEntityDescription, ...] = (
    TyphurSensorEntityDescription(
        key="status",
        translation_key="status",
        name="Status",
        icon="mdi:information-outline",
        value_fn=lambda device: get_cmd_data(device).get("globalStatus"),
    ),
    TyphurSensorEntityDescription(
        key="cooking_time",
        translation_key="cooking_time",
        name="Cooking time",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:timer-outline",
        value_fn=_first_cooking_time,
    ),
    TyphurSensorEntityDescription(
        key="remaining_cooking_time",
        translation_key="remaining_cooking_time",
        name="Remaining cooking time",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:timer-sand",
        value_fn=_remaining_cooking_time,
    ),
    TyphurSensorEntityDescription(
        key="current_temperature",
        translation_key="current_temperature",
        name="Current temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=_current_temperature,
    ),
    TyphurSensorEntityDescription(
        key="ambient_temperature",
        translation_key="ambient_temperature",
        name="Ambient temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=_ambient_temperature,
    ),
    TyphurSensorEntityDescription(
        key="target_temperature",
        translation_key="target_temperature",
        name="Target temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=_target_temperature,
    ),
    TyphurSensorEntityDescription(
        key="cooking_progress",
        translation_key="cooking_progress",
        name="Cooking progress",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=_cooking_progress,
    ),
    TyphurSensorEntityDescription(
        key="cooking_state",
        translation_key="cooking_state",
        name="Cooking state",
        icon="mdi:fire",
        value_fn=_cooking_state,
    ),
    TyphurSensorEntityDescription(
        key="battery",
        translation_key="battery",
        name="Battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda device: get_cmd_data(device).get("batteryValue"),
    ),
    TyphurSensorEntityDescription(
        key="wifi_signal",
        translation_key="wifi_signal",
        name="WiFi signal",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: get_cmd_data(device).get("wifiRssi"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TyphurConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Typhur sensors from a config entry."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = []
    for device in coordinator.data or []:
        device_id = str(device.get("deviceId"))
        if not device_id or device_id == "None":
            continue
        for description in DEVICE_SENSORS:
            entities.append(TyphurDeviceSensor(coordinator, device_id, description))
    async_add_entities(entities)


class TyphurDeviceSensor(TyphurEntity, SensorEntity):
    """A device-level Typhur sensor."""

    entity_description: TyphurSensorEntityDescription

    def __init__(
        self,
        coordinator,
        device_id: str,
        description: TyphurSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, device_id)
        self.entity_description = description
        self._attr_unique_id = f"{device_id}_{description.key}"

    @property
    def native_value(self) -> StateType:
        """Return the sensor value."""
        return self.entity_description.value_fn(self.device)




"""Sensor platform for Typhur devices."""

from __future__ import annotations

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
from .util import fahrenheit_tenths_to_celsius
from .coordinator import get_cmd_data, get_probes
from .entity import TyphurEntity

# Keys that may carry the cooking time at the device level, in minutes or seconds.
COOKING_TIME_KEYS = ("cookingTime", "cookTime", "elapsedTime", "cookingDuration")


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


def _cooking_state(device: dict[str, Any]) -> StateType:
    """Return the cooking state from the device or its first active probe."""
    state = get_cmd_data(device).get("cookingState")
    if state:
        return state
    for probe in get_probes(device):
        if probe.get("cookingState"):
            return probe.get("cookingState")
    return None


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


DEVICE_SENSORS: tuple[TyphurSensorEntityDescription, ...] = (
    TyphurSensorEntityDescription(
        key="status",
        translation_key="status",
        name="Status",
        value_fn=lambda device: get_cmd_data(device).get("globalStatus"),
    ),
    TyphurSensorEntityDescription(
        key="cooking_time",
        translation_key="cooking_time",
        name="Cooking time",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=_first_cooking_time,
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
        key="cooking_state",
        translation_key="cooking_state",
        name="Cooking state",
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
        for probe in get_probes(device):
            probe_color = probe.get("probeColor")
            if probe_color:
                entities.append(
                    TyphurProbeTemperatureSensor(
                        coordinator, device_id, str(probe_color), "curTemperature", "temperature"
                    )
                )
                entities.append(
                    TyphurProbeTemperatureSensor(
                        coordinator,
                        device_id,
                        str(probe_color),
                        "curAmbientTemperature",
                        "ambient_temperature",
                    )
                )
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


class TyphurProbeTemperatureSensor(TyphurEntity, SensorEntity):
    """Temperature sensor for a single probe (probe or ambient reading)."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(
        self,
        coordinator,
        device_id: str,
        probe_color: str,
        value_key: str,
        suffix: str,
    ) -> None:
        """Initialize the probe sensor."""
        super().__init__(coordinator, device_id)
        self._probe_color = probe_color
        self._value_key = value_key
        label = probe_color.replace("probe", "Probe ")
        self._attr_name = f"{label} {suffix.replace('_', ' ')}"
        self._attr_unique_id = f"{device_id}_{probe_color}_{suffix}"

    @property
    def native_value(self) -> StateType:
        """Return the probe temperature in Celsius."""
        for probe in get_probes(self.device):
            if probe.get("probeColor") == self._probe_color:
                return fahrenheit_tenths_to_celsius(probe.get(self._value_key))
        return None

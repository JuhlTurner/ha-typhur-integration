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
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from . import TyphurConfigEntry
from .util import fahrenheit_tenths_to_celsius
from .coordinator import TyphurDataUpdateCoordinator, get_cmd_data, get_probes
from .entity import TyphurEntity


@dataclass(frozen=True, kw_only=True)
class TyphurSensorEntityDescription(SensorEntityDescription):
    """Describes a Typhur device-level sensor."""

    value_fn: Callable[[dict[str, Any]], StateType]


@dataclass(frozen=True, kw_only=True)
class TyphurProbeSensorEntityDescription(SensorEntityDescription):
    """Describes a Typhur probe-level sensor."""

    value_fn: Callable[[dict[str, Any]], StateType]


def _first_probe(device: dict[str, Any]) -> dict[str, Any]:
    """Return the first probe of a device, or an empty dict."""
    probes = get_probes(device)
    return probes[0] if probes else {}


def _probe_cooking_state(device: dict[str, Any]) -> StateType:
    """Return the cooking state of the first probe."""
    return _first_probe(device).get("cookingState")


def _probe_cooking_time(device: dict[str, Any]) -> StateType:
    """Return the elapsed cooking time of the first probe in minutes."""
    seconds = _first_probe(device).get("curCookSec")
    if seconds is None:
        return None
    try:
        return round(float(seconds) / 60.0, 1)
    except (TypeError, ValueError):
        return None


DEVICE_SENSORS: tuple[TyphurSensorEntityDescription, ...] = (
    TyphurSensorEntityDescription(
        key="status",
        translation_key="status",
        name="Status",
        value_fn=lambda device: get_cmd_data(device).get("globalStatus"),
    ),
    TyphurSensorEntityDescription(
        key="cooking_state",
        translation_key="cooking_state",
        name="Cooking state",
        value_fn=_probe_cooking_state,
    ),
    TyphurSensorEntityDescription(
        key="cooking_time",
        translation_key="cooking_time",
        name="Cooking time",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=_probe_cooking_time,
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


def _probe_set_temperature(probe: dict[str, Any]) -> float | None:
    """Return the target temperature of a probe in Celsius."""
    for set_param in probe.get("setParams") or []:
        if not isinstance(set_param, dict):
            continue
        raw = set_param.get("setTemperature")
        if raw:
            return fahrenheit_tenths_to_celsius(raw)
    return None


def _probe_cook_seconds(probe: dict[str, Any], key: str) -> float | None:
    """Return a cook time field (in seconds) converted to minutes."""
    value = probe.get(key)
    if value is None:
        return None
    try:
        return round(float(value) / 60.0, 1)
    except (TypeError, ValueError):
        return None


PROBE_SENSORS: tuple[TyphurProbeSensorEntityDescription, ...] = (
    TyphurProbeSensorEntityDescription(
        key="temperature",
        translation_key="probe_temperature",
        name="Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda probe: fahrenheit_tenths_to_celsius(probe.get("curTemperature")),
    ),
    TyphurProbeSensorEntityDescription(
        key="ambient_temperature",
        translation_key="probe_ambient_temperature",
        name="Ambient temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda probe: fahrenheit_tenths_to_celsius(probe.get("curAmbientTemperature")),
    ),
    TyphurProbeSensorEntityDescription(
        key="target_temperature",
        translation_key="probe_target_temperature",
        name="Target temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=_probe_set_temperature,
    ),
    TyphurProbeSensorEntityDescription(
        key="battery",
        translation_key="probe_battery",
        name="Battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda probe: probe.get("batteryValue"),
    ),
    TyphurProbeSensorEntityDescription(
        key="cooking_state",
        translation_key="probe_cooking_state",
        name="Cooking state",
        value_fn=lambda probe: probe.get("cookingState"),
    ),
    TyphurProbeSensorEntityDescription(
        key="cooking_mode",
        translation_key="probe_cooking_mode",
        name="Cooking mode",
        value_fn=lambda probe: probe.get("cookingMode"),
    ),
    TyphurProbeSensorEntityDescription(
        key="cooking_time",
        translation_key="probe_cooking_time",
        name="Cooking time",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda probe: _probe_cook_seconds(probe, "curCookSec"),
    ),
    TyphurProbeSensorEntityDescription(
        key="cooking_remaining",
        translation_key="probe_cooking_remaining",
        name="Cooking remaining",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda probe: _probe_cook_seconds(probe, "curRemainedSec"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TyphurConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Typhur sensors from a config entry."""
    coordinator = entry.runtime_data
    known_probe_unique_ids: set[str] = set()

    @callback
    def _async_add_entities() -> None:
        """Create entities for any devices/probes not yet added."""
        entities: list[SensorEntity] = []
        for device in coordinator.data or []:
            device_id = str(device.get("deviceId"))
            if not device_id or device_id == "None":
                continue
            for description in DEVICE_SENSORS:
                unique_id = f"{device_id}_{description.key}"
                if unique_id not in known_probe_unique_ids:
                    known_probe_unique_ids.add(unique_id)
                    entities.append(TyphurDeviceSensor(coordinator, device_id, description))
            for probe in get_probes(device):
                probe_color = probe.get("probeColor")
                if not probe_color:
                    continue
                for description in PROBE_SENSORS:
                    unique_id = f"{device_id}_{probe_color}_{description.key}"
                    if unique_id not in known_probe_unique_ids:
                        known_probe_unique_ids.add(unique_id)
                        entities.append(
                            TyphurProbeSensor(coordinator, device_id, str(probe_color), description)
                        )
        if entities:
            async_add_entities(entities)

    _async_add_entities()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_entities))


class TyphurDeviceSensor(TyphurEntity, SensorEntity):
    """A device-level Typhur sensor."""

    entity_description: TyphurSensorEntityDescription

    def __init__(
        self,
        coordinator: TyphurDataUpdateCoordinator,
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


class TyphurProbeSensor(TyphurEntity, SensorEntity):
    """A sensor for a single probe on a Typhur device."""

    entity_description: TyphurProbeSensorEntityDescription

    def __init__(
        self,
        coordinator: TyphurDataUpdateCoordinator,
        device_id: str,
        probe_color: str,
        description: TyphurProbeSensorEntityDescription,
    ) -> None:
        """Initialize the probe sensor."""
        super().__init__(coordinator, device_id)
        self.entity_description = description
        self._probe_color = probe_color
        label = probe_color.replace("probe", "Probe ")
        self._attr_name = f"{label} {description.name}"
        self._attr_unique_id = f"{device_id}_{probe_color}_{description.key}"

    @property
    def _probe(self) -> dict[str, Any]:
        """Return this sensor's probe data."""
        for probe in get_probes(self.device):
            if probe.get("probeColor") == self._probe_color:
                return probe
        return {}

    @property
    def native_value(self) -> StateType:
        """Return the sensor value."""
        return self.entity_description.value_fn(self._probe)

    @property
    def available(self) -> bool:
        """Return True if the probe is currently present."""
        return bool(self._probe) and super().available

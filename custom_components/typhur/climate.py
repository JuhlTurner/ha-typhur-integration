"""Climate platform for Typhur devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TyphurConfigEntry
from .util import fahrenheit_tenths_to_celsius
from .coordinator import get_cmd_data, get_probes
from .entity import TyphurEntity

# cookingState values reported by the device that mean an active cook.
ACTIVE_COOKING_STATES = {"cooking", "running", "heating", "active", "working"}

MIN_TEMP_C = 0.0
MAX_TEMP_C = 300.0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TyphurConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Typhur climate entities from a config entry."""
    coordinator = entry.runtime_data
    entities = [
        TyphurClimateEntity(coordinator, str(device["deviceId"]))
        for device in coordinator.data or []
        if device.get("deviceId") is not None
    ]
    async_add_entities(entities)


class TyphurClimateEntity(TyphurEntity, ClimateEntity):
    """Climate entity representing a Typhur device's cook state.

    The current temperature is the average of all probe readings, the target
    temperature comes from the first probe's setParams, and the HVAC mode
    reflects whether the device is actively cooking.
    """

    _attr_name = None
    _attr_icon = "mdi:stove"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature(0)
    _attr_min_temp = MIN_TEMP_C
    _attr_max_temp = MAX_TEMP_C

    def __init__(self, coordinator, device_id: str) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}_climate"

    @property
    def native_current_temperature(self) -> float | None:
        """Return the average probe temperature in Celsius."""
        temps = [
            t
            for probe in get_probes(self.device)
            if (t := fahrenheit_tenths_to_celsius(probe.get("curTemperature"))) is not None
        ]
        if not temps:
            return None
        return round(sum(temps) / len(temps))

    @property
    def native_target_temperature(self) -> float | None:
        """Return the target temperature of the first probe with a setpoint."""
        for probe in get_probes(self.device):
            for set_param in probe.get("setParams") or []:
                if not isinstance(set_param, dict):
                    continue
                target = fahrenheit_tenths_to_celsius(set_param.get("setTemperature"))
                if target is not None and set_param.get("setTemperature"):
                    return target
        return None

    @property
    def hvac_mode(self) -> HVACMode:
        """Return HEAT while the device is actively cooking, otherwise OFF."""
        states = [str(get_cmd_data(self.device).get("cookingState", "")).lower()]
        states.extend(
            str(probe.get("cookingState", "")).lower() for probe in get_probes(self.device)
        )
        if any(state in ACTIVE_COOKING_STATES for state in states):
            return HVACMode.HEAT
        return HVACMode.OFF

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional cook details."""
        cmd_data = get_cmd_data(self.device)
        return {
            "global_status": cmd_data.get("globalStatus"),
            "cooking_state": next(
                (
                    probe.get("cookingState")
                    for probe in get_probes(self.device)
                    if probe.get("cookingState")
                ),
                cmd_data.get("cookingState"),
            ),
            "probes": [
                {
                    "probe": probe.get("probeColor"),
                    "temperature_c": fahrenheit_tenths_to_celsius(
                        probe.get("curTemperature")
                    ),
                    "ambient_temperature_c": fahrenheit_tenths_to_celsius(
                        probe.get("curAmbientTemperature")
                    ),
                    "target_temperature_c": fahrenheit_tenths_to_celsius(
                        next(
                            (
                                sp.get("setTemperature")
                                for sp in probe.get("setParams") or []
                                if isinstance(sp, dict) and sp.get("setTemperature")
                            ),
                            None,
                        )
                    ),
                }
                for probe in get_probes(self.device)
            ],
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set a new target temperature (not supported by the cloud API)."""
        raise NotImplementedError(
            "Setting the target temperature is not supported by the Typhur cloud API"
        )

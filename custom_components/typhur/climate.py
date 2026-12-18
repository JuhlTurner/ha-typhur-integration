"""Climate platform for Typhur devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import ClimateEntity, HVACMode
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TyphurConfigEntry
from .util import fahrenheit_tenths_to_celsius
from .coordinator import TyphurDataUpdateCoordinator, get_cmd_data, get_probes
from .entity import TyphurEntity

# cookingState values reported by the probes that mean an active cook.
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
    known_device_ids: set[str] = set()

    @callback
    def _async_add_entities() -> None:
        """Create climate entities for any devices not yet added."""
        entities: list[TyphurClimateEntity] = []
        for device in coordinator.data or []:
            device_id = str(device.get("deviceId"))
            if not device_id or device_id == "None" or device_id in known_device_ids:
                continue
            known_device_ids.add(device_id)
            entities.append(TyphurClimateEntity(coordinator, device_id))
        if entities:
            async_add_entities(entities)

    _async_add_entities()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_entities))


class TyphurClimateEntity(TyphurEntity, ClimateEntity):
    """Climate entity representing a Typhur device's cook state.

    The current temperature is the average of all probe readings, the target
    temperature comes from the first probe's setParams, and the HVAC mode
    reflects whether any probe is actively cooking.
    """

    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_min_temp = MIN_TEMP_C
    _attr_max_temp = MAX_TEMP_C

    def __init__(self, coordinator: TyphurDataUpdateCoordinator, device_id: str) -> None:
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
        return round(sum(temps) / len(temps), 1)

    @property
    def native_target_temperature(self) -> float | None:
        """Return the target temperature of the first probe with a setpoint."""
        for probe in get_probes(self.device):
            for set_param in probe.get("setParams") or []:
                if not isinstance(set_param, dict):
                    continue
                raw = set_param.get("setTemperature")
                if raw:
                    return fahrenheit_tenths_to_celsius(raw)
        return None

    @property
    def hvac_mode(self) -> HVACMode:
        """Return HEAT while any probe is actively cooking, otherwise OFF."""
        for probe in get_probes(self.device):
            state = str(probe.get("cookingState", "")).lower()
            if state in ACTIVE_COOKING_STATES:
                return HVACMode.HEAT
        return HVACMode.OFF

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional cook details."""
        cmd_data = get_cmd_data(self.device)
        probes = get_probes(self.device)
        cooking_state = next(
            (probe.get("cookingState") for probe in probes if probe.get("cookingState")),
            None,
        )
        return {
            "global_status": cmd_data.get("globalStatus"),
            "cooking_state": cooking_state,
            "target_temperature_c": self.native_target_temperature,
            "probes": [
                {
                    "probe": probe.get("probeColor"),
                    "cooking_state": probe.get("cookingState"),
                    "cooking_mode": probe.get("cookingMode"),
                    "temperature_c": fahrenheit_tenths_to_celsius(
                        probe.get("curTemperature")
                    ),
                    "ambient_temperature_c": fahrenheit_tenths_to_celsius(
                        probe.get("curAmbientTemperature")
                    ),
                    "target_temperature_c": next(
                        (
                            fahrenheit_tenths_to_celsius(sp.get("setTemperature"))
                            for sp in probe.get("setParams") or []
                            if isinstance(sp, dict) and sp.get("setTemperature")
                        ),
                        None,
                    ),
                    "cook_time_min": (
                        round(float(probe["curCookSec"]) / 60.0, 1)
                        if probe.get("curCookSec") is not None
                        else None
                    ),
                    "cook_remaining_min": (
                        round(float(probe["curRemainedSec"]) / 60.0, 1)
                        if probe.get("curRemainedSec") is not None
                        else None
                    ),
                    "battery": probe.get("batteryValue"),
                }
                for probe in probes
            ],
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set a new target temperature (not supported by the cloud API)."""
        raise NotImplementedError(
            "Setting the target temperature is not supported by the Typhur cloud API"
        )

"""Base entity for the Typhur integration."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import TyphurDataUpdateCoordinator, get_cmd_data, get_device_status


class TyphurEntity(CoordinatorEntity[TyphurDataUpdateCoordinator]):
    """Base class for Typhur entities bound to one device."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TyphurDataUpdateCoordinator, device_id: str
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._device_id = device_id
        device = self.device
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=device.get("deviceName") or "Typhur Device",
            manufacturer=MANUFACTURER,
            model=device.get("deviceModel") or "Typhur",
            sw_version=device.get("firmwareVersion"),
        )

    @property
    def available(self) -> bool:
        """Entities are available while the device reports itself online."""
        if not super().available:
            return False
        if not self.device:
            return False
        return str(get_cmd_data(self.device).get("globalStatus", "")).lower() == "online"

    @property
    def device(self) -> dict[str, Any]:
        """Return the current device payload from the coordinator."""
        for dev in self.coordinator.data or []:
            if str(dev.get("deviceId")) == self._device_id:
                return dev
        return {}

    @property
    def status(self) -> dict[str, Any]:
        """Return the latest status payload of the device."""
        return get_device_status(self.device)

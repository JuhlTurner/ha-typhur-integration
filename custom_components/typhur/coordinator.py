"""Data update coordinator for the Typhur integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TyphurApiClient, TyphurAuthError, TyphurConnectionError
from .const import DEFAULT_SCAN_INTERVAL_SECONDS, DOMAIN

_LOGGER = logging.getLogger(__name__)


def get_device_status(device: dict[str, Any]) -> dict[str, Any]:
    """Return the latest status payload of a device, or an empty dict."""
    status = device.get("lastStatusCmd")
    if isinstance(status, dict):
        return status
    return {}


def get_cmd_data(device: dict[str, Any]) -> dict[str, Any]:
    """Return the cmdData section of a device's latest status payload."""
    cmd_data = get_device_status(device).get("cmdData")
    if isinstance(cmd_data, dict):
        return cmd_data
    return {}


def get_probes(device: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the probe list of a device's latest status payload."""
    probes = get_cmd_data(device).get("probes")
    if isinstance(probes, list):
        return [p for p in probes if isinstance(p, dict)]
    return []


class TyphurDataUpdateCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Coordinator polling the Typhur cloud for all bound devices."""

    def __init__(self, hass: HomeAssistant, client: TyphurApiClient) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL_SECONDS),
        )
        self.client = client

    async def _async_update_data(self) -> list[dict[str, Any]]:
        """Fetch the latest device list (including status) from Typhur."""
        try:
            devices = await self.client.async_get_devices()
        except TyphurAuthError as err:
            raise ConfigEntryAuthFailed from err
        except TyphurConnectionError as err:
            raise UpdateFailed(str(err)) from err
        for device in devices:
            _LOGGER.debug("Typhur device payload: %s", device)
        return devices

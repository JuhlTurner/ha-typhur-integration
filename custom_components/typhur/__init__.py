"""The Typhur integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant

from .api import TyphurApiClient
from .const import CONF_COUNTRY, CONF_REGION, DOMAIN
from .coordinator import TyphurDataUpdateCoordinator

PLATFORMS: list[Platform] = [Platform.CLIMATE, Platform.SENSOR]

type TyphurConfigEntry = ConfigEntry[TyphurDataUpdateCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: TyphurConfigEntry) -> bool:
    """Set up Typhur from a config entry."""
    client = TyphurApiClient(
        hass,
        email=entry.data[CONF_EMAIL],
        password=entry.data[CONF_PASSWORD],
        region=entry.data[CONF_REGION],
        country=entry.data.get(CONF_COUNTRY) or None,
    )
    coordinator = TyphurDataUpdateCoordinator(hass, client)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TyphurConfigEntry) -> bool:
    """Unload a config entry."""
    await entry.runtime_data.client.async_close()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

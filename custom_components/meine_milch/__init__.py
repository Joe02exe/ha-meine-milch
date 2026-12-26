"""Unofficial Meine Milch integration."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import MilkConfigEntry, MilkCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: MilkConfigEntry) -> bool:
    """Set up a farm from a config entry."""
    coordinator = MilkCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MilkConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

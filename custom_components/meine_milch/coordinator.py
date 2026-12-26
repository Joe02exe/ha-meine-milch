"""Polling coordinator."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import MilkAuthError, MilkClient, MilkData, MilkError
from .const import DOMAIN, LOGGER, UPDATE_INTERVAL

type MilkConfigEntry = ConfigEntry[MilkCoordinator]


class MilkCoordinator(DataUpdateCoordinator[MilkData]):
    """Fetch the data of one farm."""

    config_entry: MilkConfigEntry

    def __init__(self, hass: HomeAssistant, entry: MilkConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = MilkClient(async_get_clientsession(hass), entry.data[CONF_TOKEN])

    async def _async_update_data(self) -> MilkData:
        try:
            return await self.client.get_data()
        except MilkAuthError as err:
            raise ConfigEntryAuthFailed("Login expired") from err
        except MilkError as err:
            raise UpdateFailed(f"Could not fetch milk data: {err}") from err

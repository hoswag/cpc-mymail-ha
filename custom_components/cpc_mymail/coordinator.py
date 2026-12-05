"""Data update coordinator for Canada Post MyMail."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import MyMailClient
from .auth import InvalidAuth, MyMailException
from .const import DOMAIN, LOGGER, UPDATE_INTERVAL
from .mail import MyMailData, build_data

if TYPE_CHECKING:
    from . import MyMailConfigEntry


class MyMailCoordinator(DataUpdateCoordinator[MyMailData]):
    """Polls MyMail for incoming and delivered mail."""

    config_entry: MyMailConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: MyMailConfigEntry, client: MyMailClient
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> MyMailData:
        try:
            notifications = await self.client.async_get_notifications()
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except MyMailException as err:
            raise UpdateFailed(str(err)) from err
        return build_data(notifications, dt_util.now().date())

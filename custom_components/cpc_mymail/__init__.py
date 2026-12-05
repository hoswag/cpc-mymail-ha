"""The Canada Post MyMail integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.httpx_client import (
    create_async_httpx_client,
    get_async_client,
)

from .api import MyMailClient
from .auth import TokenSet
from .const import API_BASE_URL, CONF_TOKEN
from .coordinator import MyMailCoordinator

PLATFORMS = [Platform.SENSOR]

type MyMailConfigEntry = ConfigEntry[MyMailCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: MyMailConfigEntry) -> bool:
    """Set up Canada Post MyMail from a config entry."""
    # Dedicated client: MyMailClient sets the Authorization header on it.
    api_http = create_async_httpx_client(hass, base_url=API_BASE_URL)
    entry.async_on_unload(api_http.aclose)

    @callback
    def _store_tokens(tokens: TokenSet) -> None:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_TOKEN: tokens.as_dict()}
        )

    stored = entry.data.get(CONF_TOKEN)
    client = MyMailClient(
        api_http=api_http,
        token_http=get_async_client(hass),
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
        tokens=TokenSet.from_dict(stored) if stored else None,
        on_tokens_updated=_store_tokens,
    )

    coordinator = MyMailCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MyMailConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

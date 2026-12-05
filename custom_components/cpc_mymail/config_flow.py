"""Config flow for Canada Post MyMail."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.httpx_client import get_async_client
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .auth import CannotConnect, InvalidAuth, TokenSet, async_login
from .const import CONF_TOKEN, DOMAIN, LOGGER

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD, autocomplete="current-password"
            )
        ),
    }
)
REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD, autocomplete="current-password"
            )
        ),
    }
)


class MyMailConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Canada Post MyMail."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for Canada Post account credentials."""
        errors: dict[str, str] = {}
        if user_input is not None:
            tokens = await self._async_login(
                user_input[CONF_USERNAME], user_input[CONF_PASSWORD], errors
            )
            if tokens is not None:
                await self.async_set_unique_id(tokens.cpcid)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_USERNAME],
                    data={**user_input, CONF_TOKEN: tokens.as_dict()},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication after the credentials stopped working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the account password again."""
        entry = self._get_reauth_entry()
        username = entry.data[CONF_USERNAME]
        errors: dict[str, str] = {}
        if user_input is not None:
            tokens = await self._async_login(
                username, user_input[CONF_PASSWORD], errors
            )
            if tokens is not None:
                await self.async_set_unique_id(tokens.cpcid)
                self._abort_if_unique_id_mismatch(reason="wrong_account")
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_TOKEN: tokens.as_dict(),
                    },
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"username": username},
            errors=errors,
        )

    async def _async_login(
        self, username: str, password: str, errors: dict[str, str]
    ) -> TokenSet | None:
        try:
            return await async_login(get_async_client(self.hass), username, password)
        except InvalidAuth:
            errors["base"] = "invalid_auth"
        except CannotConnect:
            LOGGER.exception("Error logging in to Canada Post")
            errors["base"] = "cannot_connect"
        return None

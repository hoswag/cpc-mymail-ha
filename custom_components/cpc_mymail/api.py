"""MyMail API client built on the generated bindings in ``cpc_api``."""

from __future__ import annotations

from collections.abc import Callable

import httpx2

from .auth import CannotConnect, InvalidAuth, TokenSet, async_login, async_refresh
from .const import DAY_SPAN_INCLUDING_DELIVERED, LOGGER
from .cpc_api import Client
from .cpc_api.api.default import get_notifications_cpcid
from .cpc_api.models import MyMailNotifications


class MyMailClient:
    """Keeps tokens fresh and fetches MyMail notifications."""

    def __init__(
        self,
        *,
        api_http: httpx2.AsyncClient,
        token_http: httpx2.AsyncClient,
        username: str,
        password: str,
        tokens: TokenSet | None,
        on_tokens_updated: Callable[[TokenSet], None],
    ) -> None:
        """Initialize.

        ``api_http`` must be dedicated to this client and have ``base_url`` set to
        the API base URL; its Authorization header is managed here. ``token_http``
        is used for the SSO token endpoint and may be shared.
        """
        self._api_http = api_http
        self._token_http = token_http
        self._api = Client(base_url=str(api_http.base_url)).set_async_httpx_client(
            api_http
        )
        self._username = username
        self._password = password
        self._tokens = tokens
        self._on_tokens_updated = on_tokens_updated
        if tokens is not None:
            self._apply_tokens(tokens)

    async def async_get_notifications(self) -> MyMailNotifications:
        """Fetch incoming and recently delivered mail."""
        await self._async_ensure_tokens()
        response = await self._async_fetch()
        if response.status_code == 401:
            # Token may have been revoked before its expiry; renew once and retry.
            LOGGER.debug("MyMail API returned 401, renewing tokens")
            await self._async_ensure_tokens(force=True)
            response = await self._async_fetch()

        if response.status_code in (401, 403):
            raise InvalidAuth(
                f"MyMail API rejected credentials ({response.status_code})"
            )
        if not isinstance(response.parsed, MyMailNotifications):
            raise CannotConnect(
                f"Unexpected MyMail API response ({response.status_code})"
            )
        return response.parsed

    async def _async_fetch(self):
        assert self._tokens is not None
        try:
            return await get_notifications_cpcid.asyncio_detailed(
                self._tokens.cpcid,
                client=self._api,
                day_span=DAY_SPAN_INCLUDING_DELIVERED,
            )
        except httpx2.HTTPError as err:
            raise CannotConnect(f"Error contacting MyMail API: {err}") from err
        except (ValueError, KeyError, TypeError) as err:
            raise CannotConnect(f"Malformed MyMail API response: {err}") from err

    async def _async_ensure_tokens(self, force: bool = False) -> None:
        if self._tokens is not None and not force and not self._tokens.expires_soon():
            return

        tokens: TokenSet | None = None
        if self._tokens is not None and self._tokens.refresh_token:
            try:
                tokens = await async_refresh(self._token_http, self._tokens)
            except InvalidAuth:
                LOGGER.debug("Refresh token rejected, logging in again")
        if tokens is None:
            tokens = await async_login(self._token_http, self._username, self._password)

        self._apply_tokens(tokens)
        self._on_tokens_updated(tokens)

    def _apply_tokens(self, tokens: TokenSet) -> None:
        self._tokens = tokens
        self._api_http.headers["Authorization"] = f"Bearer {tokens.bearer}"

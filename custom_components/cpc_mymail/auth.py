"""OAuth2 password-flow authentication against the Canada Post SSO."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any

import httpx2
import jwt

from .const import CLIENT_ID, SCOPE, TOKEN_URL

# Refresh this many seconds before the access token actually expires.
EXPIRY_MARGIN = 60


class MyMailException(Exception):
    """Base error for the MyMail integration."""


class InvalidAuth(MyMailException):
    """Credentials or tokens were rejected."""


class CannotConnect(MyMailException):
    """The service could not be reached or returned an unexpected response."""


@dataclass(frozen=True, slots=True)
class TokenSet:
    """Tokens returned by the SSO token endpoint."""

    access_token: str
    id_token: str
    refresh_token: str | None
    expires_at: float

    @property
    def bearer(self) -> str:
        """Bearer credential expected by the MyMail API: access and ID tokens joined by '.'."""
        return f"{self.access_token}.{self.id_token}"

    @property
    def cpcid(self) -> str:
        """Canada Post customer ID, taken from the ID token's subject."""
        claims = jwt.decode(self.id_token, options={"verify_signature": False})
        return claims["sub"]

    def expires_soon(self) -> bool:
        """Return True if the access token is expired or about to expire."""
        return time.time() >= self.expires_at - EXPIRY_MARGIN

    def as_dict(self) -> dict[str, Any]:
        """Serialize for storage in the config entry."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TokenSet:
        """Deserialize from config entry storage."""
        return cls(**data)


async def async_login(
    http: httpx2.AsyncClient, username: str, password: str
) -> TokenSet:
    """Obtain tokens with the resource owner password grant."""
    return await _async_request_token(
        http,
        {"grant_type": "password", "username": username, "password": password},
        previous=None,
    )


async def async_refresh(http: httpx2.AsyncClient, tokens: TokenSet) -> TokenSet:
    """Obtain fresh tokens with the refresh token grant."""
    if tokens.refresh_token is None:
        raise InvalidAuth("No refresh token available")
    return await _async_request_token(
        http,
        {"grant_type": "refresh_token", "refresh_token": tokens.refresh_token},
        previous=tokens,
    )


async def _async_request_token(
    http: httpx2.AsyncClient, data: dict[str, str], previous: TokenSet | None
) -> TokenSet:
    try:
        response = await http.post(
            TOKEN_URL,
            data={**data, "client_id": CLIENT_ID, "scope": SCOPE},
            headers={"Accept": "application/json"},
        )
    except httpx2.HTTPError as err:
        raise CannotConnect(f"Error contacting token endpoint: {err}") from err

    # OAuth2 reports bad credentials and expired refresh tokens as 400 invalid_grant.
    if response.status_code in (400, 401):
        raise InvalidAuth(
            f"Token request rejected ({response.status_code}): {response.text}"
        )
    if response.is_error:
        raise CannotConnect(f"Token endpoint returned {response.status_code}")

    try:
        payload = response.json()
        # A refresh response may omit tokens that did not change.
        id_token = payload.get("id_token") or (previous and previous.id_token)
        tokens = TokenSet(
            access_token=payload["access_token"],
            id_token=id_token,
            refresh_token=payload.get("refresh_token")
            or (previous and previous.refresh_token),
            expires_at=time.time() + float(payload.get("expires_in", 0)),
        )
        tokens.cpcid  # noqa: B018 - validate that the ID token is decodable
    except (ValueError, KeyError, TypeError, jwt.PyJWTError) as err:
        raise CannotConnect(f"Unexpected token response: {err}") from err
    return tokens

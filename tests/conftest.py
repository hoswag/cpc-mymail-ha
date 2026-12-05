"""Fixtures for Canada Post MyMail tests."""

from __future__ import annotations

import json
from collections.abc import Generator
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx2
import jwt
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.cpc_mymail.const import (
    API_BASE_URL,
    CONF_TOKEN,
    DOMAIN,
    TOKEN_URL,
)

CPCID = "cpc-customer-123"
USERNAME = "user@example.com"
PASSWORD = "hunter2"
NOTIFICATIONS = json.loads(
    (Path(__file__).parent / "fixtures" / "notifications.json").read_text()
)


def make_id_token(sub: str = CPCID) -> str:
    """Build an (unverified) ID token with the given subject."""
    return jwt.encode({"sub": sub}, "test-secret-that-is-long-enough-for-hs256")


class FakeCanadaPost:
    """In-memory stand-in for the Canada Post SSO and MyMail API."""

    def __init__(self) -> None:
        self.password = PASSWORD
        self.sub = CPCID
        self.valid_refresh_tokens = {"refresh-0"}
        self.valid_access_tokens: set[str] = set()
        self.notifications: dict[str, Any] = NOTIFICATIONS
        self.api_status: int | None = None
        self.token_status: int | None = None
        self.token_requests: list[dict[str, str]] = []
        self.api_requests: list[httpx2.Request] = []
        self._counter = 0

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        if str(request.url) == TOKEN_URL:
            return self._token(request)
        if str(request.url).startswith(API_BASE_URL):
            return self._api(request)
        return httpx2.Response(404)

    def _token(self, request: httpx2.Request) -> httpx2.Response:
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        self.token_requests.append(form)
        if self.token_status is not None:
            return httpx2.Response(self.token_status)
        if form.get("client_id") != "cpc-nativeapp-2020":
            return httpx2.Response(400, json={"error": "invalid_client"})
        grant = form.get("grant_type")
        if grant == "password":
            ok = form.get("username") == USERNAME and form["password"] == self.password
        elif grant == "refresh_token":
            ok = form.get("refresh_token") in self.valid_refresh_tokens
        else:
            ok = False
        if not ok:
            return httpx2.Response(400, json={"error": "invalid_grant"})

        self._counter += 1
        access = f"access-{self._counter}"
        refresh = f"refresh-{self._counter}"
        self.valid_access_tokens.add(access)
        self.valid_refresh_tokens.add(refresh)
        return httpx2.Response(
            200,
            json={
                "access_token": access,
                "id_token": make_id_token(self.sub),
                "refresh_token": refresh,
                "expires_in": 3600,
                "token_type": "bearer",
            },
        )

    def _api(self, request: httpx2.Request) -> httpx2.Response:
        self.api_requests.append(request)
        if self.api_status is not None:
            return httpx2.Response(self.api_status, json={"message": "nope"})
        auth = request.headers.get("Authorization", "")
        access, _, id_token = auth.removeprefix("Bearer ").partition(".")
        if access not in self.valid_access_tokens or not id_token:
            return httpx2.Response(401, json={"message": "Unauthorized"})
        if request.url.path != f"/mailmanager/v1/notifications/{self.sub}":
            return httpx2.Response(403, json={"message": "Forbidden"})
        return httpx2.Response(200, json=self.notifications)


@pytest.fixture
def cpc() -> Generator[FakeCanadaPost]:
    """Route all integration HTTP traffic to a fake Canada Post backend."""
    fake = FakeCanadaPost()

    def make_client(hass, *args, **kwargs) -> httpx2.AsyncClient:
        kwargs.pop("verify_ssl", None)
        return httpx2.AsyncClient(
            transport=httpx2.MockTransport(fake.handler), **kwargs
        )

    with (
        patch("custom_components.cpc_mymail.create_async_httpx_client", make_client),
        patch("custom_components.cpc_mymail.get_async_client", make_client),
        patch("custom_components.cpc_mymail.config_flow.get_async_client", make_client),
    ):
        yield fake


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A config entry with stored tokens that have already expired."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=USERNAME,
        unique_id=CPCID,
        data={
            "username": USERNAME,
            "password": PASSWORD,
            CONF_TOKEN: {
                "access_token": "expired-access",
                "id_token": make_id_token(),
                "refresh_token": "refresh-0",
                "expires_at": 0,
            },
        },
    )

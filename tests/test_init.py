"""Tests for setup, token handling and sensors."""

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.cpc_mymail.const import CONF_TOKEN

from .conftest import CPCID, FakeCanadaPost


@pytest.fixture(autouse=True)
def frozen_time(freezer) -> None:
    """2026-12-05 at noon in the test time zone (US/Pacific)."""
    freezer.move_to("2026-12-05T20:00:00+00:00")


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_sensors(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    await setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    out = hass.states.get("sensor.user_example_com_out_for_delivery")
    assert out.state == "2"
    assert out.attributes["mailpieces"] == [
        {"date": "2026-12-05", "mailer": "Example Bank", "has_ad": True},
        {"date": "2026-12-05", "mailer": None, "has_ad": False},
    ]
    assert hass.states.get("sensor.user_example_com_arriving_soon").state == "1"
    assert hass.states.get("sensor.user_example_com_delivered").state == "1"
    assert hass.states.get("sensor.user_example_com_next_delivery").state == (
        "2026-12-05"
    )

    request = cpc.api_requests[-1]
    assert request.url.path == f"/mailmanager/v1/notifications/{CPCID}"
    assert request.url.params["daySpan"] == "-7"


async def test_expired_token_is_refreshed_and_stored(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    await setup(hass, config_entry)

    assert [r["grant_type"] for r in cpc.token_requests] == ["refresh_token"]
    assert config_entry.data[CONF_TOKEN]["access_token"] == "access-1"
    assert config_entry.data[CONF_TOKEN]["refresh_token"] == "refresh-1"


async def test_rejected_refresh_falls_back_to_password(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    cpc.valid_refresh_tokens.clear()
    await setup(hass, config_entry)

    assert config_entry.state is ConfigEntryState.LOADED
    assert [r["grant_type"] for r in cpc.token_requests] == [
        "refresh_token",
        "password",
    ]


async def test_revoked_token_is_renewed_on_401(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    await setup(hass, config_entry)
    cpc.valid_access_tokens.clear()

    await config_entry.runtime_data.async_refresh()

    assert config_entry.runtime_data.last_update_success
    assert len(cpc.api_requests) == 3


async def test_bad_credentials_start_reauth(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    cpc.valid_refresh_tokens.clear()
    cpc.password = "changed"
    await setup(hass, config_entry)

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_forbidden_starts_reauth(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    cpc.api_status = 403
    await setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert hass.config_entries.flow.async_progress()


async def test_server_error_retries_setup(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    cpc.api_status = 500
    await setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(
    hass: HomeAssistant, cpc: FakeCanadaPost, config_entry: MockConfigEntry
) -> None:
    await setup(hass, config_entry)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED

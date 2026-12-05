# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A Home Assistant custom integration (domain `cpc_mymail`) for Canada Post **MyMail**, distributed through HACS. It mirrors the Canada Post app: mail out for delivery, arriving soon, and delivered. Licensed under AGPL-3.0. Targets HA ≥ 2026.11 and Python 3.14.

## Commands

```shell
uv sync                                   # dev env (homeassistant, pytest-homeassistant, generator, ruff)
./scripts/generate_client.sh              # REQUIRED before running anything: generates cpc_api/
uv run pytest                             # all tests
uv run pytest tests/test_init.py::test_sensors   # single test
uv run ruff check --fix . && uv run ruff format .
```

## Generated API bindings

- `custom_components/cpc_mymail/cpc_api/` is generated from the upstream OpenAPI spec (https://github.com/hoswag/cpc-openapi, `cpc.yml`) by `openapi-python-client` (pinned in `pyproject.toml`). It is **gitignored and must never be committed or hand-edited**. If the API needs to change, the spec upstream is what changes. Generator options live in `scripts/openapi-generator.yml`.
- Because the bindings aren't in git, users can't install from the repo tree. `.github/workflows/release.yml` generates them on release publish and attaches `cpc_mymail.zip`. `hacs.json` uses `zip_release`. The workflow also stamps `manifest.json`'s `version` from the tag; the committed version stays `0.0.0`.
- The generated code imports only `httpx2` and `attrs`, which HA ships (HA moved from `httpx` to `httpx2` in 2026.11), so `manifest.json` has no `requirements`. Re-check this if you bump the generator.

## Architecture

- `auth.py`: hand-written OAuth2 password and refresh-token grants against the Canada Post SSO. The token endpoint is not a path in the spec, so it isn't generated. Quirks taken from the spec: `client_id=cpc-nativeapp-2020`, no secret. The API bearer is `{access_token}.{id_token}`. The `cpcid` path parameter is the ID token's `sub` claim, decoded without verification.
- `api.py`: `MyMailClient` wraps the generated `get_notifications_cpcid`. It owns a dedicated httpx2 client (`base_url` = API, `Authorization` header updated in place on token changes); token requests go through HA's shared client. Token renewal order: refresh token → password login. A 401 forces one renewal and a retry. Persistent 401/403 raises `InvalidAuth`, which the coordinator turns into `ConfigEntryAuthFailed`, which starts the reauth flow.
- Config entry data holds `username`, `password` and the serialized `TokenSet` (`token`). Tokens are written back to the entry whenever they change, so restarts don't force a login. The unique ID is the `cpcid`.
- `mail.py`: classification rule: date before today → delivered; otherwise `ServiceType == 25` → arriving soon; anything else → out for delivery. Requests use `daySpan=-7` so delivered mail is included.
- `sensor.py`: three count sensors (one per `MailCategory`, with an unrecorded `mailpieces` attribute) plus a `next_delivery` date sensor. Mailer names follow HA's language (En/Fr).

## Testing notes

- Tests use HA's `pytest-homeassistant` package. **Not** `pytest-homeassistant-custom-component`: it is abandoned at HA 2026.10 and breaks on httpx2. Import helpers from `pytest_homeassistant.common`.
- `addopts = "-p no:respx"` is required so HA can alias `httpx` → `httpx2` before respx imports it. respx doesn't intercept httpx2 traffic, so tests use `FakeCanadaPost` in `tests/conftest.py`, an `httpx2.MockTransport` that emulates both the SSO token endpoint and the API. It's wired in by patching `create_async_httpx_client`/`get_async_client` in the integration modules.
- Keep `strings.json` and `translations/en.json` in sync (plus `fr.json`).

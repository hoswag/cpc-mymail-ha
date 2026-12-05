# Canada Post MyMail Integration for Home Assistant
This integration adds the MyMail functionality to Home Assistant. Users who wish to use this must have registered for MyMail ahead of time.

Available functionality mirrors that of the Canada Post mobile app, including viewing mail that's out for delivery, delivered soon, and already delivered.

## Installation

Requires Home Assistant 2026.11 or newer.

### HACS
Add this repository as a custom repository (category: Integration), install **Canada Post MyMail**, and restart Home Assistant.

### Manual
Download `cpc_mymail.zip` from the [latest release](https://github.com/hoswag/cpc-mymail-ha/releases/latest) and extract it into `config/custom_components/cpc_mymail/`, then restart Home Assistant.

Copying the folder straight from the repository won't work: the API bindings are generated at release time and aren't committed.

## Setup
Go to **Settings → Devices & services → Add integration → Canada Post MyMail** and sign in with your Canada Post account email and password.

## Entities

| Sensor | Value | Attributes |
| --- | --- | --- |
| Out for delivery | Number of mailpieces out for delivery today | `mailpieces`: date, mailer, has_ad |
| Arriving soon | Number of mailpieces expected in the coming days | `mailpieces` |
| Delivered | Number of mailpieces delivered in the past 7 days | `mailpieces` |
| Next delivery | Earliest date with undelivered mail | — |

Data is refreshed every 30 minutes.

## Development

The MyMail API client is generated from the [OpenAPI spec](https://github.com/hoswag/cpc-openapi) with [openapi-python-client](https://github.com/openapi-generators/openapi-python-client). Requires [uv](https://docs.astral.sh/uv/).

```shell
uv sync                         # install dev dependencies
./scripts/generate_client.sh    # generate custom_components/cpc_mymail/cpc_api
uv run pytest                   # run tests
uv run ruff check . && uv run ruff format .
```

To generate from a local copy of the spec, set `CPC_SPEC=path/to/cpc.yml`.

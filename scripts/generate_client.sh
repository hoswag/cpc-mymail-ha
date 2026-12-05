#!/usr/bin/env bash
# Generate the MyMail API Python bindings from the OpenAPI spec.
# The output is gitignored; run this after cloning and whenever the spec changes.
#
# CPC_SPEC may be a URL or a local file path (defaults to the upstream spec).
set -euo pipefail
cd "$(dirname "$0")/.."

SPEC="${CPC_SPEC:-https://raw.githubusercontent.com/hoswag/cpc-openapi/refs/heads/master/cpc.yml}"
OUT="custom_components/cpc_mymail/cpc_api"

if [[ "$SPEC" =~ ^https?:// ]]; then
    source_args=(--url "$SPEC")
else
    source_args=(--path "$SPEC")
fi

uv run openapi-python-client generate "${source_args[@]}" \
    --config scripts/openapi-generator.yml \
    --meta none \
    --output-path "$OUT" \
    --overwrite
rm -rf "$OUT/.ruff_cache"

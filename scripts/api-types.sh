#!/bin/sh
# Erzeugt frontend/src/api/schema.d.ts aus dem OpenAPI-Schema des Backends.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp --suffix=.json)
trap 'rm -f "$tmp"' EXIT
(cd "$root/backend" && uv run python -m vitalboard.openapi) >"$tmp"
cd "$root/frontend"
npx --yes -p openapi-typescript@7 -p typescript@5 openapi-typescript "$tmp" -o src/api/schema.d.ts

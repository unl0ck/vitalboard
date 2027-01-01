#!/bin/sh
# Frische Datenbank, Worker und Server mit dem gebauten Frontend, für die Browser-Tests.
# Voraussetzung: scripts/test-db.sh läuft und frontend/dist ist gebaut.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
docker exec vitalboard-test-db psql -q -U postgres \
  -c 'DROP DATABASE IF EXISTS vitalboard_e2e_test WITH (FORCE)' \
  -c 'CREATE DATABASE vitalboard_e2e_test'
cd "$root/backend"
uv run vitalboard migrate
uv run vitalboard worker &
trap 'kill $! 2>/dev/null' EXIT INT TERM
uv run vitalboard serve

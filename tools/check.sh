#!/usr/bin/env bash
# Checks the two Python tools: ruff, the format check and pytest. Needs uv.
set -euo pipefail
cd "$(dirname "$0")"
for tool in slop-lint claim-diff; do
  (cd "$tool" && uv sync --frozen -q && uv run --frozen ruff check . && uv run --frozen ruff format --check . && uv run --frozen pytest -q)
done

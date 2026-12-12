#!/usr/bin/env bash
# Запуск тестов в локальном venv
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements-dev.txt
.venv/bin/pytest -q

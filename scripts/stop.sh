#!/usr/bin/env bash
# Остановка. Данные сохраняются (volume). Для полной очистки: ./scripts/stop.sh -v
cd "$(dirname "$0")/.."
docker compose down "$@"

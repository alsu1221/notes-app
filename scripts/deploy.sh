#!/usr/bin/env bash
# ДЕПЛОЙ: упаковывает артефакт в контейнер и поднимает приложение + мониторинг.
#  - локально / у преподавателя:  ./scripts/build.sh && ./scripts/deploy.sh
#  - на сервере из CI:            APP_IMAGE=ghcr.io/user/repo:sha ./scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

export APP_VERSION="${APP_VERSION:-$(cat dist/VERSION 2>/dev/null || echo dev)}"

if [ -n "${APP_IMAGE:-}" ]; then
  echo "==> Деплой готового образа $APP_IMAGE"
  docker compose pull app
  docker compose up -d --remove-orphans
else
  [ -f dist/app.tar.gz ] || ./scripts/build.sh
  echo "==> Сборка образа из артефакта и запуск"
  docker compose up -d --build --remove-orphans
fi

echo "==> Ждём health check..."
for i in $(seq 1 30); do
  if curl -fsS http://localhost:8000/health >/dev/null 2>&1; then
    echo "Приложение:   http://localhost:8000"
    echo "Статус:       http://localhost:8000/status"
    echo "Метрики:      http://localhost:8000/metrics"
    echo "Grafana:      http://localhost:3000  (дашборд 'Notes App', admin/admin)"
    echo "Prometheus:   http://localhost:9090"
    docker image prune -f >/dev/null
    exit 0
  fi
  sleep 2
done
echo "!! Приложение не поднялось"; docker compose logs --tail=50 app; exit 1

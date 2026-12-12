# Notes App — CI/CD + Docker + мониторинг

Веб-приложение «Заметки» (Python/Flask): добавлять, редактировать, удалять заметки. Нужно только для проверки пайплайна.

## Быстрый запуск (для проверяющего)
Нужны: Docker с compose-плагином, bash, python3, curl.

    git clone <URL_РЕПОЗИТОРИЯ> && cd notes-app
    ./scripts/build.sh     # тесты + артефакт dist/app.tar.gz
    ./scripts/deploy.sh    # образ из артефакта + запуск приложения и мониторинга

| Что | Адрес |
|---|---|
| Приложение | http://localhost:8000 |
| Статус/ресурсы/посещения | http://localhost:8000/status |
| Health check | http://localhost:8000/health |
| Метрики Prometheus | http://localhost:8000/metrics |
| Grafana (дашборд «Notes App») | http://localhost:3000 (просмотр без логина; админ admin/admin) |
| Prometheus | http://localhost:9090 |

Остановка: `./scripts/stop.sh` (данные сохраняются), полная очистка: `./scripts/stop.sh -v`.

## Как редактировать приложение
Правим `app/main.py` → `./scripts/build.sh && ./scripts/deploy.sh`. Данные заметок лежат в docker volume `appdata`, при передеплое не теряются.

## Пайплайн (.github/workflows/ci-cd.yml)
push в main → test → build (артефакт `dist/app.tar.gz` сохраняется в GitHub Artifacts) → image (Dockerfile берёт артефакт, образ пушится в ghcr.io) → deploy (по SSH на сервер, `docker compose pull && up -d`).

Секреты репозитория: `SSH_HOST`, `SSH_USER`, `SSH_KEY` (приватный ключ).
На сервере нужен установленный Docker. Пакет в GHCR можно сделать public, либо деплой сам делает docker login токеном.

## Метрики
- Ресурсы: потребляемые (cAdvisor, node-exporter) и доступные (лимит контейнера, память/диск хоста) — Grafana и /status
- Health check: `/health`, `HEALTHCHECK` в Dockerfile, панель `up{job="app"}`
- Посещения в час: `app_visits_total` (`increase(...[1h])`), `app_visits_current_hour`, таблица по часам на /status

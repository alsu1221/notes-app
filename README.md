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

Из-за отсутствия внешнего сервера живой ссылки на приложение и метрики нет — прикладываю скриншоты работы.

Интерфейс приложения: заметки создаются и редактируются.


<img width="1479" height="468" alt="1" src="https://github.com/user-attachments/assets/8ad9678c-9bf3-43f7-a29f-59f5ad170191" />


<img width="1168" height="538" alt="2" src="https://github.com/user-attachments/assets/1ffa9e81-8e14-41b3-9540-1ddaa56fc512" />


Статус и метрики: здоровье приложения, ресурсы (CPU, память, диск) и посещения по часам.


<img width="1196" height="922" alt="3" src="https://github.com/user-attachments/assets/e718d7ee-88d7-4f0a-bdb1-6f5753c03d5b" />


<img width="1201" height="971" alt="image" src="https://github.com/user-attachments/assets/e7395282-8ee8-4342-9820-1559cc3dbd29" />


<img width="1007" height="868" alt="image" src="https://github.com/user-attachments/assets/eaf6d1ac-d897-43df-9c7e-4924864fdd12" />


Grafana: дашборд с метриками здоровья и посещений в час.


<img width="1280" height="546" alt="4" src="https://github.com/user-attachments/assets/6ff7d133-8e37-4c01-9758-51cac52a7df4" />


GitHub Actions: вкладка Actions с зелёными шагами проверки и сборки образа.

<img width="1280" height="541" alt="5" src="https://github.com/user-attachments/assets/3cfecd3c-4406-4553-9747-0b8d048e9757" />

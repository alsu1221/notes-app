#!/usr/bin/env bash
# СБОРКА: тесты -> артефакт dist/app.tar.gz (его потом берёт Dockerfile)
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${APP_VERSION:-$(git rev-parse --short HEAD 2>/dev/null || echo dev)}"
echo "==> Сборка версии $VERSION"

if [ "${SKIP_TESTS:-0}" != "1" ]; then
  echo "==> Тесты"
  ./scripts/test.sh
fi

echo "==> Упаковка артефакта"
rm -rf dist && mkdir -p dist
echo "$VERSION" > app/VERSION
tar --exclude='__pycache__' -czf dist/app.tar.gz app requirements.txt
rm -f app/VERSION
echo "$VERSION" > dist/VERSION
echo "==> Готово: dist/app.tar.gz ($(du -h dist/app.tar.gz | cut -f1))"

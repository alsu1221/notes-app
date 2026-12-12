FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 DATA_DIR=/data
WORKDIR /srv

# Берём артефакт сборки (dist/app.tar.gz) и распаковываем в образ
COPY dist/app.tar.gz /tmp/app.tar.gz
RUN tar -xzf /tmp/app.tar.gz -C /srv && rm /tmp/app.tar.gz \
    && pip install --no-cache-dir -r requirements.txt \
    && useradd -r -u 1000 appuser && mkdir /data && chown appuser /data

USER appuser
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health',timeout=2).status==200 else 1)"

# 1 воркер + потоки: метрики Prometheus живут в памяти процесса
CMD ["sh", "-c", "APP_VERSION=$(cat /srv/app/VERSION) exec gunicorn -w 1 --threads 4 -b 0.0.0.0:8000 app.main:app"]

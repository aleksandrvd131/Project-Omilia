# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder

WORKDIR /app

# Установка системных утилит сборки
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src/ ./src/

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

FROM python:3.12-slim AS runner

WORKDIR /app

# Непривилегированный пользователь для запуска контейнера
RUN groupadd -g 10001 appuser && \
    useradd -u 10001 -g appuser -s /bin/bash -m appuser

COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY --chown=appuser:appuser src/ ./src/
COPY --chown=appuser:appuser pyproject.toml README.md ./

RUN mkdir -p /app/data && \
    chown -R appuser:appuser /app /usr/local/lib/python3.12/site-packages/project_omilia

USER appuser

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    OMILIA_DB_PATH=/app/data/omilia.db

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/gestures')" || exit 1

CMD ["sh", "-c", "python3 -m project_omilia.sync_db && exec uvicorn project_omilia.app:app --host 0.0.0.0 --port 8000 --workers 1"]

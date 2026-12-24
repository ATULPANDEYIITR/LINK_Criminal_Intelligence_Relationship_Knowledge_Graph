FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LINK_APP_ENV=production \
    LINK_SEED_DEMO=false \
    LINK_DATABASE_PATH=/app/data/link_graph.sqlite3 \
    LINK_HOST=0.0.0.0 \
    LINK_PORT=8000

WORKDIR /app
COPY pyproject.toml README.md ./
COPY main.py ./
COPY src ./src

RUN python -m pip install --no-cache-dir . \
    && groupadd --system link \
    && useradd --system --gid link --home-dir /app --shell /usr/sbin/nologin link \
    && mkdir -p /app/data \
    && chown -R link:link /app

USER link:link
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=3)" || exit 1

CMD ["python", "main.py"]

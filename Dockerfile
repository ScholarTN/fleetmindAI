# Single-container build: React frontend + FastAPI backend in one image.
# Used by render.yaml (one free web service). The separate backend/ and
# frontend/ images remain available for docker-compose deployments.

# ---- frontend ----
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build

# ---- backend + static frontend ----
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STATIC_DIR=/app/static
WORKDIR /app
COPY backend/requirements/base.txt requirements/base.txt
RUN pip install -r requirements/base.txt
COPY backend/ .
COPY --from=web /web/dist /app/static
RUN chmod +x scripts/entrypoint.sh && useradd --create-home fleetmind && chown -R fleetmind /app
USER fleetmind
EXPOSE 8000
ENTRYPOINT ["scripts/entrypoint.sh"]
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]

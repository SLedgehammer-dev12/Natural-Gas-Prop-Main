# syntax=docker/dockerfile:1

# ---- Frontend build -------------------------------------------------------
FROM node:22-bookworm-slim AS frontend
WORKDIR /app/webapp/frontend
COPY webapp/frontend/package.json webapp/frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY webapp/frontend ./
RUN npm run build

# ---- Runtime --------------------------------------------------------------
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NGPROP_WEB_MODE=1 \
    NGPROP_HOST=0.0.0.0 \
    NGPROP_PORT=8080 \
    HOME=/tmp

WORKDIR /app

# DejaVu Sans provides Turkish glyph support for fpdf2 without installing matplotlib.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY webapp/requirements-web.txt ./webapp/requirements-web.txt
RUN pip install -r webapp/requirements-web.txt

COPY natural_gas_main ./natural_gas_main
COPY webapp/backend ./webapp/backend
COPY webapp/run_web.py ./webapp/run_web.py
COPY --from=frontend /app/webapp/frontend/dist ./webapp/frontend/dist

RUN useradd --create-home --uid 10001 ngprop
USER ngprop

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=3)"

# Fail-closed default: running with 0.0.0.0 requires NGPROP_ALLOW_REMOTE=1.
CMD ["python", "webapp/run_web.py"]

# syntax=docker/dockerfile:1

FROM python:3.13-slim AS base

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies first for better layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy project source and install project package
COPY manage.py ./
COPY config ./config
COPY apps ./apps
RUN uv sync --frozen --no-dev

# Collect static assets (Django Admin CSS/JS) for WhiteNoise to serve under Gunicorn
RUN uv run --no-sync python manage.py collectstatic --noinput

# Ensure persistent data directory exists for SQLite
RUN mkdir -p /app/data

EXPOSE 8080

CMD ["sh", "-c", "uv run --no-sync python manage.py migrate --noinput && uv run --no-sync gunicorn config.wsgi:application --bind 0.0.0.0:8080 --workers 2"]

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

RUN pip install --no-cache-dir uv==0.8.18
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY collector ./collector
COPY pipeline ./pipeline

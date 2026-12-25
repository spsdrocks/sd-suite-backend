FROM python:3.13-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /code

COPY pyproject.toml uv.lock /code/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/code/.venv/bin:$PATH"

WORKDIR /code

RUN adduser --disabled-password --gecos "" appuser

COPY --from=builder --chown=appuser:appuser /code/.venv /code/.venv
COPY --chown=appuser:appuser ./src /code/src
COPY --chown=appuser:appuser alembic.ini /code/
COPY --chown=appuser:appuser ./alembic /code/alembic

USER appuser

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --frozen --no-install-project --no-dev

COPY src ./src
COPY manage.py ./
RUN uv sync --frozen --no-dev

FROM python:3.13-slim-bookworm

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/src /app/src
COPY --from=builder /app/manage.py /app/manage.py

EXPOSE 8000
CMD ["uvicorn", "citeguard.config.asgi:application", "--host", "0.0.0.0", "--port", "8000"]

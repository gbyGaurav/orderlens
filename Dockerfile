# Multi-stage Dockerfile for OrderLens
# Stage 1: Build & dependency resolution
FROM python:3.11-slim AS builder

WORKDIR /app

# Install uv for fast, reliable package management
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependency manifests
COPY pyproject.toml README.md ./

# Install dependencies into .venv
RUN uv sync --no-dev --frozen || uv sync --no-dev

# Stage 2: Minimal runtime image
FROM python:3.11-slim AS runner

WORKDIR /app

# Create non-root user
RUN addgroup --system --gid 1001 appgroup && \
    adduser --system --uid 1001 --gid 1001 appuser

# Copy virtual environment and application code
COPY --from=builder /app/.venv /app/.venv
COPY src/ /app/src/
COPY data/seed/ /app/data/seed/
COPY .env.example /app/.env.example

# Environment configuration
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8000

# Fix permissions for SQLite database write
RUN chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')" || exit 1

CMD ["uvicorn", "orderlens.main:app", "--host", "0.0.0.0", "--port", "8000"]

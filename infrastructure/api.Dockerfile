FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock alembic.ini ./
COPY packages/resonance packages/resonance
COPY apps/api apps/api
COPY migrations migrations
COPY scripts scripts
RUN uv sync --frozen --all-packages --all-extras --no-dev
# synthetic demo world (deterministic, seed 20261201)
RUN uv run python scripts/generate_synthetic.py
EXPOSE 8000
CMD ["sh", "-c", "uv run alembic upgrade head && uv run --directory apps/api uvicorn somewhere_api.main:app --host 0.0.0.0 --port 8000"]

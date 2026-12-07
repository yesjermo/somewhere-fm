# One container for hosting: FastAPI on $PORT serves /api and /ws and proxies pages to Next.js.
# The demo world is generated at build time; with no DATABASE_URL, accounts live in SQLite on the
# container disk, which free hosts wipe on every restart or deploy.
FROM node:22-slim AS web
WORKDIR /app
# empty = same origin, so the browser calls /api on whatever host serves the page
ENV NEXT_PUBLIC_API_URL=""
COPY packages/design-system packages/design-system
COPY packages/shared-types packages/shared-types
COPY apps/web/package.json apps/web/package-lock.json apps/web/
RUN npm --prefix apps/web ci
COPY apps/web apps/web
RUN npm --prefix apps/web run build && npm --prefix apps/web prune --omit=dev

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY pyproject.toml uv.lock alembic.ini ./
COPY packages/resonance packages/resonance
COPY packages/design-system packages/design-system
COPY packages/shared-types packages/shared-types
COPY apps/api apps/api
COPY migrations migrations
COPY scripts scripts
RUN uv sync --frozen --all-packages --no-dev && uv run python scripts/generate_synthetic.py
COPY --from=web /app/apps/web apps/web
COPY infrastructure/start.sh /app/start.sh
ENV ENVIRONMENT=production
EXPOSE 8000
CMD ["/app/start.sh"]

# One container: the built React frontend served by the Python backend, which runs Hermes in-process.
FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.14-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY scripts/fetch_hermes.py ./scripts/
RUN uv run --no-project python scripts/fetch_hermes.py && uv sync --frozen --no-dev --no-install-project
COPY src/ ./src/
RUN uv sync --frozen --no-dev
COPY --from=web /web/dist ./web/dist
COPY data/knowledge_base/seed.json ./data/knowledge_base/seed.json
ENV WEB_DIST=/app/web/dist HERMES_HOME=/app/.hermes-home PORT=8000 KNOWLEDGE_SEED=/app/data/knowledge_base/seed.json
EXPOSE 8000
# --proxy-headers: behind the host's proxy, the visitor's address (for the run limit per visitor, #16)
# comes from X-Forwarded-For. A visitor who fakes that header and clears cookies starts a fresh count:
# good enough for a demo. The NLI model runs apart, from nli.Dockerfile.
CMD ["sh", "-c", "uv run --no-dev uvicorn --factory pricing_agent.main:build --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips '*'"]

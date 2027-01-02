FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM python:3.14-slim AS api
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.14-slim
COPY --from=api /app/.venv /app/.venv
COPY --from=web /web/dist /app/web
RUN install -d -o 1000 -g 1000 /data/uploads /data/logs
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    VITALBOARD_HOST=0.0.0.0 \
    VITALBOARD_UPLOAD_DIR=/data/uploads \
    VITALBOARD_STATIC_DIR=/app/web
USER 1000:1000
EXPOSE 8000
CMD ["vitalboard", "serve"]

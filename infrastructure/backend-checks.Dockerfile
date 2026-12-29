ARG AUTHLAB_BACKEND_IMAGE=distributed-authlab-backend:08b
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

# This local base is the actual runtime image built on the integration host.
# Build it first; this validation image is not deployed or published.
FROM ${AUTHLAB_BACKEND_IMAGE} AS checks
USER 0:0
COPY --from=uv /uv /uvx /bin/
WORKDIR /workspace
ENV UV_PROJECT_ENVIRONMENT=/opt/check-venv \
    UV_NO_DEV=0 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-install-project \
    && uv export --locked --no-dev --no-hashes --no-emit-project > /opt/runtime-requirements.txt
COPY --chown=10001:10001 backend/tests ./tests
COPY --chown=10001:10001 backend/alembic ./alembic
COPY --chown=10001:10001 backend/alembic.ini ./alembic.ini
ENV PATH="/opt/check-venv/bin:${PATH}" \
    PYTHONPATH=/app \
    COVERAGE_FILE=/tmp/authlab-coverage \
    RUFF_CACHE_DIR=/tmp/ruff-cache
USER 10001:10001
CMD ["pytest", "-q", "-o", "cache_dir=/tmp/pytest-cache"]

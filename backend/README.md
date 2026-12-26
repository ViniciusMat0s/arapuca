# Backend

## Local Windows development

Use Python 3.12 or newer and `uv`. If needed, install uv on Windows with `winget install --id astral-sh.uv -e`, then open a new PowerShell session. From this directory, synchronize the committed lockfile and run the API:

```powershell
uv sync --locked
uv run uvicorn app.main:app --reload
```

The API listens on `http://127.0.0.1:8000`. `GET /health/live` reports process liveness without contacting external services. `GET /health/ready` returns HTTP 503 until both PostgreSQL and Redis are configured and reachable. This phase does not create or start those services; run Linux services and real integration checks in the authorized Kali VM.

Configuration is read from process environment variables with the `AUTHLAB_` prefix or runtime-mounted files selected by `AUTHLAB_SECRETS_DIR`. There are no committed environment files or default credentials. For example, set `AUTHLAB_ENVIRONMENT=development`; `AUTHLAB_CORS_ORIGINS`, when used, is a JSON array of exact HTTP(S) origins with no paths. Lab, staging, and production require both database and Redis URLs and fail startup validation if either is absent or malformed. See [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md) for environment isolation and future Vault/Docker Secrets integration. Never put real values in shell history, source control, or logs.

## Checks

```powershell
uv run --locked pytest
uv run --locked ruff check app tests
uv run --locked mypy app
uv run --locked bandit -r app
uv run --locked pip-audit
```

The test suite includes ASGI integration checks and mocked dependency-readiness cases. It does not replace an integration run against PostgreSQL and Redis in the Kali VM.

# Backend

## Local development (Windows, macOS, Linux)

Use Python 3.12 or newer and `uv`. If needed, install uv on Windows with `winget install --id astral-sh.uv -e`, then open a new PowerShell session. From this directory, synchronize the committed lockfile and run the API:

```powershell
uv sync --locked
uv run uvicorn app.main:app --reload
```

The API listens on `http://127.0.0.1:8000`. `GET /health/live` reports process liveness without contacting external services. `GET /health/ready` returns HTTP 503 until both PostgreSQL and Redis are configured and reachable. The Python application is intended to run natively on Windows, macOS, and Linux; development uses Windows without WSL. PostgreSQL/Redis-backed lab services and real integration checks are reserved for the authorized Kali VM. This phase was exercised on Windows only.

Configuration is read from process environment variables with the `AUTHLAB_` prefix or runtime-mounted files selected by `AUTHLAB_SECRETS_DIR`. There are no committed environment files or default credentials. For example, set `AUTHLAB_ENVIRONMENT=development`; `AUTHLAB_CORS_ORIGINS`, when used, is a JSON array of exact HTTP(S) origins with no paths. Lab, staging, and production require both database and Redis URLs and fail startup validation if either is absent or malformed. See [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md) for environment isolation and future Vault/Docker Secrets integration. Never put real values in shell history, source control, or logs.

## Administrative identity (PROMPT 05)

After applying migrations, run `uv run python -m app.cli bootstrap-admin --email "admin@example.invalid" --display-name "Lab Administrator"`, replacing the synthetic email with the operator's address. The command prompts for the password without putting it in command history. It initializes the administrator with MFA and prints the TOTP provisioning URI and one-time recovery codes once. Store them in an approved secret store before closing the terminal. There is no default administrator or password; the command refuses to run after bootstrap has completed.

The API exposes cookie-backed `/api/auth/*` endpoints and protected `/api/admin/*` routes. Sessions are opaque, CSRF-protected, and server-side; the database stores only a digest of the session value. Lab/staging/production also require runtime encryption-key, SMTP, HTTPS reset URL, database, Redis, and secure-cookie configuration. Details and operational limits are in [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md).

## Checks

```powershell
uv run --locked pytest
uv run --locked ruff check app tests
uv run --locked mypy app
uv run --locked bandit -r app
uv run --locked pip-audit
```

The test suite includes ASGI integration checks and mocked dependency-readiness cases. It does not replace an integration run against PostgreSQL and Redis in the Kali VM.

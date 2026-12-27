# Deployment and runtime configuration

This document describes the backend configuration boundary. It does not define a production topology or claim that PostgreSQL, Redis, Vault, or Docker deployment has been implemented.

## Environments

Use distinct credentials and secret-store paths for `development`, `test`, `lab`, `staging`, and `production`. Never reuse database or Redis credentials between environments.

| Environment | Database/Redis settings | Notes |
|---|---|---|
| `development` | Optional | The API can start without services; readiness returns 503 until configured services answer. |
| `test` | Optional | Unit and ASGI tests use synthetic settings and controlled dependency fakes. Do not point test runs at production. |
| `lab` | Required | Use only the authorized Kali lab services and lab-specific credentials. |
| `staging` | Required | Use credentials and data isolated from lab and production. |
| `production` | Required | Startup validation fails if either URL is missing or invalid. |

Set `AUTHLAB_ENVIRONMENT` to the selected environment. The accepted setting names are listed in [`backend/.env.example`](../backend/.env.example); it contains no secret values and is not loaded by the application. Pydantic Settings reads only `AUTHLAB_` process variables and mounted secret files. `VITE_*` variables are not a backend source.

## Runtime secret sources

Secrets can be injected as process environment variables or supplied as files in a mounted directory selected by `AUTHLAB_SECRETS_DIR`. For file injection, use files named `AUTHLAB_DATABASE_URL` and `AUTHLAB_REDIS_URL`, with each file containing one complete connection URL. The environment values take precedence over mounted files. Do not print these values or include them in shell history, command arguments, logs, diagnostics, source control, or images.

The settings object stores connection URLs as `SecretStr`; validation messages use generic errors and hide input values. Each deployment must provision distinct values through its own protected mechanism. On Windows, protect local files with user-specific ACLs. On Kali/Linux, restrict mount permissions to the service account.

## Vault and Docker Secrets

Vault integration is a future deployment decision. The application does not connect to Vault and no Vault token or client is implemented. A deployment agent may retrieve a secret using its approved workload identity and inject it into the process or mount files before starting the application.

Docker Secrets can provide files to a container at runtime; when container deployment is added, mount only the required secret files and set `AUTHLAB_SECRETS_DIR` to that mount. Do not bake secret files into an image. Docker Compose and service manifests are not part of this phase.

## Local native run (Windows, macOS, Linux)

From `backend/`, run `uv sync --locked`, then `uv run uvicorn app.main:app --reload`. This Python application is designed to run natively on Windows and macOS as well as Linux; the current implementation session validated Windows only. The process environment can set non-secret options directly. Keep service URLs out of command-line literals; use a protected local injection mechanism. PostgreSQL and Redis may be remote or locally provisioned on the developer's supported OS. Kali is reserved for isolated Linux lab services and end-to-end checks when those lab components are implemented.

## PostgreSQL schema (PROMPT 04)

The application does not create or upgrade tables at startup. Install locked dependencies and inject `AUTHLAB_DATABASE_URL` through the protected runtime mechanism above. Alembic accepts PostgreSQL URLs through application settings. On the authorized Kali lab VM, provision a disposable PostgreSQL database and then run from `backend/`:

```powershell
uv sync --locked
uv run alembic upgrade head
uv run alembic current
```

For rollback validation, use only a disposable database and run `uv run alembic downgrade base`; this drops the schema. Never run downgrade against a database with data. The migration was upgraded and downgraded against disposable SQLite on Windows. This validates the migration lifecycle and rollback path, but does not prove PostgreSQL-specific behavior. Live PostgreSQL verification remains a tracked integration task; no Kali VM is required to develop or run the application itself.

## Administrative bootstrap and session configuration (PROMPT 05)

After applying migrations, run `uv run python -m app.cli bootstrap-admin --email "admin@example.invalid" --display-name "Lab Administrator"` from `backend/`, replacing the synthetic email with the operator's address. Enter the password at the hidden prompts. The CLI creates the only initial administrator, enables TOTP, and prints the provisioning URI and one-time recovery codes. Transfer them to the operator's approved secret store and do not retain terminal transcripts. Bootstrap refuses a second initialization.

Set `AUTHLAB_AUTH_ENCRYPTION_KEY` to a runtime-injected base64 encoding of 32 random bytes. It encrypts TOTP seeds with AES-GCM. The application does not generate or persist a replacement key: loss makes stored TOTP seeds unavailable; rotation and recovery are not yet implemented. Lab, staging, and production fail startup without this key, database/Redis, secure cookies, HTTPS reset URL, SMTP host, and sender configuration. SMTP credentials, if used, must be paired and injected at runtime.

Use HTTPS at the deployment edge and set `AUTHLAB_SESSION_COOKIE_SECURE=true`. Reset delivery uses SMTP STARTTLS; no real SMTP provider has been configured or exercised. The reset token is placed in the URL fragment, so frontend code must submit it to `/api/auth/password-reset/complete` without logging it. Until a frontend exists, do not claim the recovery flow is end-to-end usable.

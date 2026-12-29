# Deployment and runtime configuration

The private VPS integration and its operating limits are documented in [VPS_INTEGRATION.md](VPS_INTEGRATION.md); validation and gate evidence are in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

This document describes the backend configuration boundary. PostgreSQL, Valkey, backend and frontend now run in a separate private Compose project on the authorized VPS. Production topology and Vault integration remain pending.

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

Secrets can be injected as process environment variables or supplied as files in a mounted directory selected by `AUTHLAB_SECRETS_DIR`. Existing deployments may provide a complete URL in `AUTHLAB_DATABASE_URL` as a mounted secret file. The local Compose setup instead provides a credential-free `AUTHLAB_DATABASE_URL` and a separate `AUTHLAB_DATABASE_PASSWORD_FILE`; SQLAlchemy passes the mounted password through driver `connect_args`, not through the URL or process environment. The environment values take precedence over mounted files. Do not print secret values or include them in shell history, command arguments, logs, diagnostics, source control, or images.

The settings object stores connection URLs as `SecretStr`; validation messages use generic errors and hide input values. Each deployment must provision distinct values through its own protected mechanism. On Windows, protect local files with user-specific ACLs. On Kali/Linux, restrict mount permissions to the service account.

## Vault and Docker Secrets

Vault integration is a future deployment decision. The application does not connect to Vault and no Vault token or client is implemented. A deployment agent may retrieve a secret using its approved workload identity and inject it into the process or mount files before starting the application.

Docker Secrets provide the database password and authentication encryption key as runtime files in the local Compose configuration. The backend sets `AUTHLAB_SECRETS_DIR=/run/secrets`; `AUTHLAB_AUTH_ENCRYPTION_KEY` is loaded from a mounted file and `AUTHLAB_DATABASE_PASSWORD_FILE` points to a separate mounted password. The Compose file binds host ports to loopback and is a development baseline only. No secret file is baked into an image. Vault integration, production topology, and release image digests remain future work.

## Local native run (Windows, macOS, Linux)

From `backend/`, run `uv sync --locked`, then `uv run uvicorn app.main:app --reload`. Native Windows and containerized Linux VPS execution were validated; macOS remains pending. The process environment can set non-secret options directly. Keep service URLs out of command-line literals; use a protected local injection mechanism. PostgreSQL and a Redis-protocol cache may be remote or locally provisioned on the developer's supported OS. Kali is one supported Linux integration-test environment when those lab components are implemented, not a runtime requirement for users.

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

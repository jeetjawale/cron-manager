# CronManager

CronManager is a self-hosted cron job manager with a React UI, Flask API, PostgreSQL storage, live execution logs, role-based access control, pipelines, webhooks, backup/restore, and optional AI-assisted cron generation.

## Project Status

CronManager is currently best described as a self-hosted alpha for real-world internal use.

The backend runtime model, migrations, and API test suite are already substantial, but operators should still review the deployment and security notes carefully before exposing the app to untrusted networks.

Additional project docs:

- [CONTRIBUTING.md](CONTRIBUTING.md)
- [SECURITY.md](SECURITY.md)
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md)

## Stack

- Frontend: React, Vite
- Backend: Flask, Flask-SocketIO, APScheduler
- Database: PostgreSQL
- Auth: JWT access tokens, refresh-token sessions, API keys
- Async execution: queue-backed worker

## Runtime Model

There are two supported queue execution modes:

- Dev/test: `WORKER_MODE=inline`
  The API process kicks a one-shot background worker thread after queue inserts. This is simple and works well for local development and CI.
- Production: `WORKER_MODE=external`
  The API only enqueues work. Run `backend/scripts/run_worker.py` as a separate process.

This separation is intentional. Production should not depend on request-triggered worker threads. When `DEBUG=false`, the backend now rejects `WORKER_MODE=inline`, `SHELL_RUNNER=local`, insecure cookies, missing field-encryption keys, and unsafe shell fallback.

Shell execution remains the main trust boundary to evaluate before production rollout. Read [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md) before exposing shell jobs to other users or networks.

For operator guidance on process split, HTTPS, upgrades, backups, restore, and secret handling, read [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Requirements

- Python 3.10+
- Node.js 18+
- PostgreSQL 14+

## Quick Start

1. Clone the repo.

```bash
git clone https://github.com/YOUR_USERNAME/cron-manager.git
cd cron-manager
```

2. Configure environment.

```bash
cp .env.example .env
```

Edit `.env` and set at least:

```env
DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
JWT_SECRET_KEY=example-jwt-secret-do-not-use-in-production
FIELD_ENCRYPT_KEY=example-field-encryption-key-change-me-before-production
WORKER_MODE=external
SHELL_RUNNER=docker
```

3. Install dependencies.

```bash
make backend-install
make frontend-install
```

4. Run migrations.

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make db-migrate
```

5. Start the app.

Backend API for local development:

```bash
make backend-dev
```

Dedicated local scheduler for cron testing:

```bash
make scheduler-dev
```

Frontend:

```bash
make frontend-dev
```

Open `http://localhost:5173`.

`make backend-dev` intentionally overrides the production guards with local-only settings: `DEBUG=true`, `RUN_SCHEDULER=false`, `WORKER_MODE=inline`, `SHELL_RUNNER=local`, and a development-only `FIELD_ENCRYPT_KEY` so encrypted env vars and node passwords work during local testing.

Use `make scheduler-dev` in a second terminal whenever you want cron jobs to keep firing reliably during local browser testing.

## Developer Commands

Repo-level commands:

```bash
make backend-install
make frontend-install
make db-migrate
make db-reset
make backend-dev
make backend-prod
make worker
make scheduler
make scheduler-dev
make runner
make frontend-dev
make compose-build
make compose-up
make compose-down
make compose-migrate
make test-py
make test-py-testdb
make test-py-devdb
make test-prod-smoke
make test-prod-integration
make test-bash
```

Notes:

- `make db-reset` requires `DATABASE_URL` in your shell.
- `make backend-dev` forces `RUN_SCHEDULER=false`, `WORKER_MODE=inline`, and `SHELL_RUNNER=local`.
- `make scheduler-dev` runs a dedicated local scheduler process against the same dev database.
- `make backend-prod` starts only the API process. Pair it with `make worker`, `make runner`, and `make scheduler` for scheduled jobs.
- `make compose-up` starts PostgreSQL, API, worker, runner, scheduler, and frontend containers.
- `make test-py` refuses to run unless `TEST_DATABASE_URL` is explicitly set.
- `make test-py-testdb` targets `cronmanager_test` by default.
- `make test-py-devdb` is intentionally destructive and uses `DATABASE_URL`.
- `make test-prod-smoke` validates the guarded production runtime shape against a real database without requiring Docker sandbox warmup.
- `make test-prod-integration` is destructive and boots API, worker, runner, and scheduler subprocesses against `TEST_DATABASE_URL`.

## Database Reset

To fully clear app data and recreate the schema:

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make db-reset
```

That drops and recreates the `public` schema, then reapplies migrations.

## Testing

### Pytest suite

The repo includes an HTTP-level pytest suite under `backend/tests`.

Run it with:

```bash
make test-py
```

Recommended safer option:

```bash
make test-py-testdb
```

If you want to point pytest at a specific database:

```bash
export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
make test-py
```

If you intentionally want to run pytest against your main dev database:

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make test-py-devdb
```

Warning: the pytest suite drops and recreates the `public` schema of the target database before each run.

### Bash compatibility suite

The original end-to-end shell test is still useful as a broad compatibility pass:

```bash
make test-bash
```

### Frontend validation

From the frontend directory:

```bash
npm run lint
npm run build
```

### Browser auth/session coverage

There is now a Playwright browser suite for auth/session lifecycle coverage under `frontend/e2e`.

Run it with:

```bash
export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
cd frontend
npm run test:e2e
```

Notes:

- The Playwright suite starts a real backend and Vite frontend automatically.
- It resets the target database schema before each run, so use a dedicated test database.
- It currently covers forced logout after password change and logout/login WebSocket auth reset behavior.

## Production

Read [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) before exposing the app to real users or networks.

Recommended production process split:

1. API process

```bash
cd backend
DEBUG=false WORKER_MODE=external RUN_SCHEDULER=false python app.py
```

2. Worker process

```bash
cd backend
DEBUG=false WORKER_MODE=external python scripts/run_worker.py
```

3. Runner process

```bash
cd backend
DEBUG=false WORKER_MODE=external python scripts/run_runner.py
```

4. Scheduler process

```bash
cd backend
DEBUG=false RUN_SCHEDULER=true WORKER_MODE=external python scripts/run_scheduler.py
```

The production API process should not embed the scheduler. Run exactly one dedicated scheduler process per database.

### Docker Compose

The repo now includes a `docker-compose.yml` that runs:

- `postgres`
- `api`
- `worker`
- `runner`
- `scheduler`
- `frontend`

Boot the stack with:

```bash
make compose-build
make compose-up
make compose-migrate
```

Then open:

- Frontend: `http://localhost:4173`
- API: `http://localhost:5000`

Notes:

- The backend containers mount `/var/run/docker.sock` so shell jobs can launch their sandbox containers.
- Docker socket access should still be treated as high trust. The job sandbox reduces per-job exposure, but it does not remove host-level risk from daemon access.
- Replace the placeholder `JWT_SECRET_KEY` and `FIELD_ENCRYPT_KEY` values in `docker-compose.yml` before exposing the stack outside local development.
- `COOKIE_SECURE` is set to `false` in the compose file because it is intended for local HTTP testing. Put the app behind HTTPS before flipping it to `true`.
- Non-empty `env_vars`, SSH passwords, and node passwords now require `FIELD_ENCRYPT_KEY` to be configured.
- The Compose file is a starting point for self-hosted deployments, not a hardened managed-service recipe. Use [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the operational checklist.

## Configuration

Important variables:

```env
DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
PORT=5000
DEBUG=true
FRONTEND_URL=http://localhost:5173
RUN_SCHEDULER=true
WORKER_MODE=external
WORKER_POLL_SECONDS=1.0
SHELL_RUNNER=docker
ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK=false
UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED=false
COOKIE_SECURE=false
FIELD_ENCRYPT_KEY=
ANTHROPIC_API_KEY=
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASS=
SMTP_TO=
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

## API Notes

- The first registered user becomes `admin`.
- Authenticated API calls use `Authorization: Bearer <token>`.
- API keys can also be passed via `X-API-Key`.
- Public webhooks use `/api/webhooks/trigger/<secret>`.

## Current Gaps

- The shell compatibility test remains broader than the new pytest suite.
- The README assumes local PostgreSQL management tools such as `psql` are available.
- Docker Compose is suitable for self-hosted installs, but there is still no Kubernetes or managed-cloud deployment story.
- Shell execution still depends on a high-trust runtime model when Docker socket access is used.
- Sensitive-field encryption is configuration-dependent and should be treated as mandatory for serious deployments.
- Browser-level integration coverage now exists for auth/session and live-log socket lifecycle, but broader end-to-end UI coverage is still limited.

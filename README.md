# cron-manager

[![CI](https://github.com/jeetjawale/cron-manager/actions/workflows/api-tests.yml/badge.svg)](https://github.com/jeetjawale/cron-manager/actions/workflows/api-tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)](frontend/package.json)

`cron-manager` is a self-hosted web application for managing scheduled jobs. The repository contains a Flask API, a React/Vite frontend, PostgreSQL migrations, a queue-backed worker, a scheduler process, a runner process for shell execution, live execution logs, role-based access control, pipelines, webhooks, backups, and optional AI-assisted cron expression generation.

This project can execute operator-supplied commands. Review [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) before exposing it outside a trusted environment.

Project docs:

- [CONTRIBUTING.md](CONTRIBUTING.md)
- [SECURITY.md](SECURITY.md)
- [SUPPORT.md](SUPPORT.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/api.md](docs/api.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md)
- [docs/dependency-locking.md](docs/dependency-locking.md)

## Features

Features below are derived from the backend routes, services, migrations, tests, and frontend pages in this repository.

- Job management for shell, HTTP, SSH, and port-check jobs.
- Cron scheduling through APScheduler.
- Manual job runs and cancellation.
- Queue-backed execution with separate API, worker, runner, and scheduler roles.
- Live execution logs over Socket.IO.
- Execution history, status views, SVG status badges, and analytics.
- Pipelines with run history and cancellation.
- Job dependency support through the `depends_on` job field.
- Webhook generation, triggering, and revocation.
- Job export/import backup endpoints.
- Node and SSH credential management.
- User registration, login, refresh-token sessions, logout, and password reset flows.
- Roles and permissions for `admin`, `manager`, and `user`.
- User invites and API keys.
- Audit log endpoint and frontend page.
- Notification settings with SMTP and Telegram integrations.
- Optional AI cron generation through `ANTHROPIC_API_KEY`.
- Docker-backed shell runner with resource limits and a local shell mode for development.
- PostgreSQL migrations and schema tracking.
- Backend pytest suite, frontend Playwright suite, and Bash API compatibility test.

## Architecture

The application is split into a browser frontend, a Flask control plane, PostgreSQL storage, and background process roles.

```text
cron-manager/
├── backend/
│   ├── app.py                 # Flask app, blueprints, Socket.IO, health/metrics
│   ├── config.py              # Runtime configuration and production guards
│   ├── migrations/            # PostgreSQL SQL migrations
│   ├── models/database.py     # psycopg2 pool and migration runner
│   ├── routes/                # API route blueprints
│   ├── scripts/               # Worker, runner, scheduler, migration, smoke scripts
│   ├── services/              # Auth, jobs, execution, scheduler, notifications, security
│   └── tests/                 # Backend pytest suite
├── frontend/
│   ├── src/                   # React app, pages, components, context, hooks
│   ├── e2e/                   # Playwright browser tests
│   ├── package.json           # Frontend dependencies and scripts
│   └── vite.config.js         # Vite dev proxy for API and Socket.IO
├── docs/
│   ├── api.md
│   ├── architecture.md
│   ├── dependency-locking.md
│   ├── DEPLOYMENT.md
│   └── SECURITY_MODEL.md
├── docker-compose.yml
├── Makefile
└── test_cronmanager.sh
```

Runtime roles:

- API: serves REST routes and Socket.IO.
- Worker: drains `execution_queue`.
- Runner: executes shell jobs through runner tasks; this is the only Compose service with Docker socket access.
- Scheduler: loads enabled cron jobs and enqueues due work.
- PostgreSQL: stores users, jobs, executions, queues, tokens, logs, pipelines, credentials, and migrations.
- Frontend: React SPA served by Vite in development and by Nginx in the included Dockerfile.

## Tech Stack

Backend:

- Python 3.10+ target; Docker and CI use Python 3.11.
- Flask `3.1.3`
- Flask-CORS `6.0.2`
- Flask-JWT-Extended `4.7.1`
- Flask-SocketIO `5.6.1`
- APScheduler `3.11.2`
- bcrypt `5.0.0`
- cryptography `>=42.0.0`
- Paramiko `4.0.0`
- psutil `>=6.0.0`
- psycopg2-binary `>=2.9.10`
- gevent, gevent-websocket, and gunicorn for production serving.

Frontend:

- React `^19.2.4`
- React DOM `^19.2.4`
- React Router DOM `^7.13.1`
- Vite `^8.0.0`
- Axios `^1.13.6`
- Recharts `^3.8.0`
- Socket.IO Client `^4.8.3`
- vis-timeline `^8.5.0`
- Playwright `^1.59.1`
- ESLint `^9.39.4`

Storage and deployment:

- PostgreSQL, with PostgreSQL `16` in `docker-compose.yml`.
- Docker Compose services for PostgreSQL, API, worker, scheduler, runner, and frontend.
- Optional systemd/Nginx deployment script in `deploy.sh`.

## Prerequisites

- Python 3.11 recommended. CI and Docker backend images use Python 3.11.
- Node.js 20 recommended. The frontend Dockerfile and CI use Node 20.
- npm.
- PostgreSQL 14 or newer. The Compose file uses PostgreSQL 16.
- Docker and Docker Compose if you use the Compose stack or Docker-backed shell runner.
- `psql` for `make db-reset`.

## Installation

Clone the repository:

```bash
git clone https://github.com/jeetjawale/cron-manager.git
cd cron-manager
```

Create local environment configuration:

```bash
cp .env.example .env
```

Install backend and frontend dependencies:

```bash
make backend-install
make frontend-install
```

Apply migrations to your configured database:

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make db-migrate
```

## Local Development

Start the backend API in local development mode:

```bash
make backend-dev
```

`make backend-dev` runs the Flask app with local-only overrides: `DEBUG=true`, `RUN_SCHEDULER=false`, `WORKER_MODE=inline`, `SHELL_RUNNER=local`, and a development field-encryption key.

Start the frontend:

```bash
make frontend-dev
```

Open:

```text
http://localhost:5173
```

Run a dedicated local scheduler in a separate terminal when you want cron jobs to keep firing during browser testing:

```bash
make scheduler-dev
```

Other useful development commands:

```bash
make db-reset
make lint-py
make fmt-py-check
cd frontend && npm run lint
cd frontend && npm run build
```

`make db-reset` drops and recreates the `public` schema for `DATABASE_URL`.

## Docker Setup

Docker Compose is present and starts all application roles:

```bash
make compose-build
make compose-up
make compose-migrate
```

Services:

- `postgres`: PostgreSQL 16 database.
- `api`: Flask API.
- `worker`: execution queue worker.
- `scheduler`: APScheduler process.
- `runner`: runner process with `/var/run/docker.sock` mounted for Docker-backed shell jobs.
- `frontend`: Vite-built frontend served by Nginx on host port `4173`.

Open:

```text
http://localhost:4173
```

Stop the stack:

```bash
make compose-down
```

Security note: the Docker socket is mounted only on the `runner` service in `docker-compose.yml`. Treat the runner as high-trust infrastructure because Docker daemon access is powerful even when individual jobs are sandboxed.

## Usage Examples

The examples below mirror route shapes used by `test_cronmanager.sh` and `frontend/src/api.js`.

Register the first user. The first registered user becomes `admin`:

```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!"}'
```

Log in and extract a token from the JSON response:

```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!"}'
```

Create a shell job:

```bash
curl -X POST http://localhost:5000/api/jobs/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Echo Test",
    "command": "echo hello",
    "job_type": "shell",
    "cron_expr": "* * * * *",
    "enabled": 1,
    "tags": "[\"test\"]",
    "env_vars": "{}",
    "retry_count": 0,
    "retry_delay": 60,
    "timeout_seconds": 10,
    "notify_on_fail": 0,
    "notify_on_recover": 0
  }'
```

Run a job immediately:

```bash
curl -X POST http://localhost:5000/api/jobs/1/run \
  -H "Authorization: Bearer $TOKEN"
```

Check health:

```bash
curl http://localhost:5000/api/health
```

## API Reference

The API is implemented as Flask blueprints in `backend/routes/`.

| Area | Routes |
| --- | --- |
| Health and metrics | `GET /api/health`, `GET /api/metrics` |
| Auth and account | `/api/auth/register`, `/api/auth/login`, `/api/auth/refresh`, `/api/auth/logout`, `/api/auth/me`, `/api/auth/password/change`, `/api/auth/password-reset/*` |
| Users and access | `/api/auth/users`, `/api/auth/invites`, `/api/auth/api-keys`, `/api/auth/sessions`, `/api/auth/permissions`, `/api/auth/onboarding/*` |
| Jobs | `GET/POST /api/jobs/`, `PUT/DELETE /api/jobs/<id>`, `/api/jobs/<id>/toggle`, `/api/jobs/<id>/run`, `/api/jobs/<id>/cancel`, `/api/jobs/bulk`, `/api/jobs/tags`, `/api/jobs/check-command` |
| Executions | `/api/executions/`, `/api/executions/job/<job_id>`, `/api/executions/job/<job_id>/live` |
| Pipelines | `/api/pipelines/`, `/api/pipelines/<id>`, `/api/pipelines/<id>/run`, `/api/pipelines/<id>/runs`, `/api/pipelines/runs/<run_id>/cancel` |
| Nodes | `/api/nodes/`, `/api/nodes/<id>`, `/api/nodes/<id>/test` |
| SSH credentials | `/api/ssh-credentials/`, `/api/ssh-credentials/<id>` |
| Webhooks | `/api/webhooks/generate/<job_id>`, `/api/webhooks/trigger/<secret>`, `/api/webhooks/revoke/<job_id>` |
| Backup | `/api/backup/export`, `/api/backup/import` |
| Analytics | `/api/analytics/summary`, `/api/analytics/runs_per_hour`, `/api/analytics/runs_per_day`, `/api/analytics/job_stats`, `/api/analytics/recent_failures`, `/api/analytics/sparkline/<job_id>` |
| Status | `/api/status/jobs`, `/api/status/jobs/<job_id>`, `/api/status/badge/<job_id>` |
| Audit | `/api/audit/` |
| AI | `/api/ai/cron` |

Authenticated requests use `Authorization: Bearer <token>`. API keys may be provided through `X-API-Key` or as a bearer token beginning with `cmk_`.

## Environment Variables

Values below are derived from `backend/config.py`, scripts, tests, Docker files, Compose config, and frontend code. Examples are safe dummy values.

| Name | Description | Example | Required |
| --- | --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection URL used by backend processes. | `postgresql://cronmanager:example-password@localhost:5432/cronmanager` | Yes |
| `TEST_DATABASE_URL` | PostgreSQL URL used by backend and E2E tests. Tests reset this schema. | `postgresql://cronmanager:example-password@localhost:5432/cronmanager_test` | Tests |
| `TEST_DB_MAINTENANCE_DB` | Maintenance database used by `ensure_test_db.py`. | `postgres` | No |
| `DB_POOL_MIN` | Minimum psycopg2 pool size. | `2` | No |
| `DB_POOL_MAX` | Maximum psycopg2 pool size. | `20` | No |
| `POSTGRES_DB` | Database name for the Compose PostgreSQL container. | `cronmanager` | Compose |
| `POSTGRES_USER` | Database user for the Compose PostgreSQL container. | `cronmanager` | Compose |
| `POSTGRES_PASSWORD` | Database password used by Compose. | `example-password` | Compose |
| `PORT` | Flask API port. | `5000` | No |
| `DEBUG` | Enables development behavior. Production guards expect `false`. | `true` | No |
| `FRONTEND_URL` | Allowed frontend origin for CORS and Socket.IO. | `http://localhost:5173` | No |
| `JWT_SECRET_KEY` | JWT signing key. Must be changed for production and at least 32 chars when `DEBUG=false`. | `replace-with-32-plus-character-secret` | Production |
| `JWT_ACCESS_TOKEN_MINUTES` | JWT access token lifetime in minutes. | `15` | No |
| `REFRESH_TOKEN_DAYS` | Refresh-token lifetime in days. | `30` | No |
| `REFRESH_TOKEN_COOKIE_NAME` | Refresh-token cookie name. | `cm_refresh_token` | No |
| `COOKIE_SECURE` | Marks refresh cookie secure. Required for non-local production HTTPS deployments. | `true` | Production |
| `INITIAL_ADMIN_BOOTSTRAP_TOKEN` | Optional token for first-admin bootstrap registration. | `bootstrap-token-for-admin-setup` | No |
| `PASSWORD_RESET_DEBUG_TOKENS` | Returns password reset tokens in responses for debug/test flows. | `false` | No |
| `FIELD_ENCRYPT_KEY` | Key material used to encrypt sensitive stored fields. Required by runtime validation. | `replace-with-32-plus-character-secret` | Yes |
| `SSH_KEY_ROOT` | Restricts SSH key path usage to a server-managed directory. | `/var/lib/cronmanager/ssh-keys` | No |
| `NORMALIZE_LEGACY_SECRETS_ON_STARTUP` | Encrypts legacy plaintext job env vars at startup when possible. | `true` | No |
| `WORKER_MODE` | `inline` for dev/test, `external` for separate worker process. | `external` | No |
| `WORKER_POLL_SECONDS` | Worker queue polling interval. | `1.0` | No |
| `RUN_SCHEDULER` | Enables scheduler in the current process role. | `false` | No |
| `SCHEDULER_SYNC_SECONDS` | Scheduler database sync interval. | `15` | No |
| `PROCESS_STALE_JOB_THRESHOLD_SECONDS` | Age threshold for stale running jobs. | `3600` | No |
| `PROCESS_HEARTBEAT_SECONDS` | Heartbeat write interval for process roles. | `5` | No |
| `PROCESS_STALE_SECONDS` | Heartbeat freshness window used by health/metrics. | `20` | No |
| `RUNNER_POLL_SECONDS` | Runner task polling interval. | `1.0` | No |
| `RUNNER_TASK_TIMEOUT_GRACE_SECONDS` | Grace period around runner task timeout handling. | `15` | No |
| `SHELL_RUNNER` | Shell execution backend: `docker` or `local`. Production requires `docker`. | `docker` | No |
| `ENFORCE_RUNTIME_GUARDS` | Raises on invalid runtime configuration. | `true` | No |
| `DOCKER_SANDBOX_IMAGE` | Docker image used for sandboxed shell jobs. | `busybox:1.36.1` | No |
| `DOCKER_SANDBOX_CPUS` | CPU limit for sandboxed shell jobs. | `1.0` | No |
| `DOCKER_SANDBOX_MEMORY` | Memory limit for sandboxed shell jobs. | `256m` | No |
| `DOCKER_SANDBOX_PIDS_LIMIT` | PID limit for sandboxed shell jobs. | `128` | No |
| `DOCKER_SANDBOX_TMPFS_SIZE` | tmpfs size for sandboxed shell jobs. | `64m` | No |
| `SKIP_SANDBOX_WARMUP` | Skips Docker sandbox warmup during startup/tests. | `false` | No |
| `LOG_RETENTION_DAYS` | Execution log retention window. | `30` | No |
| `ANTHROPIC_API_KEY` | Optional key for `/api/ai/cron`. | `sk-ant-example` | No |
| `TELEGRAM_BOT_TOKEN` | Optional Telegram bot token for notifications. | `123456:example-token` | No |
| `TELEGRAM_CHAT_ID` | Optional Telegram chat ID for notifications. | `123456789` | No |
| `SMTP_HOST` | Optional SMTP host for email notifications. | `smtp.gmail.com` | No |
| `SMTP_PORT` | SMTP port. | `587` | No |
| `SMTP_USER` | SMTP username. | `alerts@example.com` | No |
| `SMTP_PASS` | SMTP password or app password. | `example-app-password` | No |
| `SMTP_TO` | Default notification recipient. | `alerts@example.com` | No |
| `VITE_API_URL` | Frontend build/runtime API base URL. If unset, Vite dev proxy uses `/api`. | `http://localhost:5000` | No |
| `TEST_PORT` | Backend test server port. | `5001` | Tests |
| `TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN` | Bootstrap token used by backend tests. | `example-test-bootstrap-token` | Tests |
| `E2E_BACKEND_PORT` | Backend port used by Playwright config. | `5001` | E2E |
| `E2E_FRONTEND_PORT` | Frontend port used by Playwright config. | `4173` | E2E |
| `E2E_FRONTEND_URL` | Frontend URL passed to the E2E backend server. | `http://127.0.0.1:4173` | E2E |
| `PROD_TEST_SHELL_RUNNER` | Shell runner mode for production integration check. | `local` | Tests |
| `PROD_TEST_API_PORT` | API port for production integration check. | `5002` | Tests |
| `CI` | Used by Playwright config to avoid reusing existing dev servers. | `true` | CI |
| `ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK` | Present in examples/Makefile, but no current backend consumer was found. | `false` | No |

## Testing

Backend tests require a PostgreSQL test database. The pytest suite resets the target schema.

Run the default backend test command only when `TEST_DATABASE_URL` is set:

```bash
export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
make test-py
```

Use the repository's default dedicated test database URL:

```bash
make test-py-testdb
```

Create/ensure the local test database and run pytest:

```bash
make test-py-local
```

Run the Bash API compatibility suite against a running backend:

```bash
make test-bash
```

Run production checks:

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make test-prod-smoke

export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
make test-prod-integration
```

Run frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

Run Playwright E2E tests:

```bash
export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
cd frontend
npm run test:e2e
```

Run the full local verification set when PostgreSQL and Playwright browsers are
available:

```bash
make verify
```

Coverage reporting is not currently configured.

## Deployment

Deployment documentation exists in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). The supported production shape is:

1. PostgreSQL.
2. API process with `RUN_SCHEDULER=false`.
3. Worker process.
4. Runner process.
5. Scheduler process with `RUN_SCHEDULER=true`.
6. Reverse proxy with HTTPS and WebSocket support.

Manual backend process commands from the repository:

```bash
cd backend
DEBUG=false WORKER_MODE=external RUN_SCHEDULER=false SHELL_RUNNER=docker COOKIE_SECURE=true venv/bin/python app.py
```

```bash
cd backend
DEBUG=false WORKER_MODE=external SHELL_RUNNER=docker venv/bin/python scripts/run_worker.py
```

```bash
cd backend
DEBUG=false WORKER_MODE=external SHELL_RUNNER=docker venv/bin/python scripts/run_runner.py
```

```bash
cd backend
DEBUG=false RUN_SCHEDULER=true WORKER_MODE=external SHELL_RUNNER=docker venv/bin/python scripts/run_scheduler.py
```

The repository also includes `deploy.sh`, which configures a single-host Nginx/systemd deployment. It expects `/etc/cron-manager.env` to exist with real secrets before it writes systemd units.

## Troubleshooting

- `DATABASE_URL must be set`: configure `DATABASE_URL` or `TEST_DATABASE_URL` before running migrations/tests.
- `FIELD_ENCRYPT_KEY is required`: set `FIELD_ENCRYPT_KEY`; runtime validation requires it, and sensitive job/node/SSH data depends on it.
- `WORKER_MODE=inline is only allowed when DEBUG=true`: use `WORKER_MODE=external` for production roles.
- `SHELL_RUNNER=docker is required when DEBUG=false`: production runtime guards reject local shell execution.
- `COOKIE_SECURE=true is required when DEBUG=false`: set secure cookies for non-local HTTPS deployments.
- Docker sandbox warmup fails: confirm Docker is installed and the runner process can access the Docker daemon, or use `SKIP_SANDBOX_WARMUP=true` only for tests/smoke checks.
- Pytest resets the wrong database: use `TEST_DATABASE_URL` pointing to a dedicated test database; do not point it at production or a database you need to keep.
- Frontend cannot reach API in development: Vite proxies `/api` and `/socket.io` to `http://localhost:5000`; make sure `make backend-dev` is running.
- WebSocket connection fails behind a proxy: ensure `/socket.io` supports WebSocket upgrades and forwards the expected host/proxy headers.

## Roadmap / Known Gaps

These items are derived from existing docs, comments, and repository configuration gaps:

- Add coverage reporting before publishing a coverage badge.
- Add formal API schema generation if route-level Markdown documentation is not enough.
- Revisit backend dependency locking when tagged releases need reproducible Python environments.
- Keep production-path tests aligned with the API/worker/runner/scheduler deployment split.
- Treat Docker-backed shell execution as a high-trust boundary and continue tightening runner isolation.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for contributor setup, branch naming, commit conventions, tests, linting, and pull request expectations.

## License

This project is licensed under the [MIT License](LICENSE).

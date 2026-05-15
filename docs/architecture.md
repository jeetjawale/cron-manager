# Architecture

`cron-manager` is a self-hosted web application for defining, scheduling,
running, observing, and backing up cron-style jobs.

The repository is organized around a React frontend, a Flask API control plane,
PostgreSQL storage, and separate process roles for queue execution and
scheduling.

## Repository Layout

```text
backend/
  app.py                 Flask app, blueprints, Socket.IO, health, metrics
  config.py              Environment-driven configuration and runtime guards
  migrations/            PostgreSQL migrations
  models/database.py     psycopg2 connection pool and migration runner
  routes/                REST API blueprints
  scripts/               process entrypoints and operational checks
  services/              domain logic for auth, jobs, execution, queues, security
  tests/                 pytest API and service coverage

frontend/
  src/api.js             Axios API wrapper
  src/App.jsx            routing and authenticated layout
  src/pages/             route-level UI pages
  src/components/        shared UI and job/log components
  src/context/           auth and toast context
  e2e/                   Playwright browser tests

docs/
  DEPLOYMENT.md          production process split and operations
  SECURITY_MODEL.md      runner and shell execution trust boundaries
```

## Runtime Components

### Frontend

The frontend is a Vite/React single-page app. It uses:

- `frontend/src/api.js` for API calls through Axios.
- `frontend/src/context` for auth/session state.
- `frontend/src/App.jsx` for guarded routes and navigation.
- `socket.io-client` for live log updates.

In local development, `frontend/vite.config.js` proxies `/api` and `/socket.io`
to the Flask backend at `http://localhost:5000`.

### API Process

`backend/app.py` creates the Flask application, configures JWT, CORS, Socket.IO,
request logging, health checks, metrics, and route blueprints.

Registered API areas:

- auth and account management
- jobs
- executions
- pipelines
- nodes
- SSH credentials
- backup/import/export
- webhooks
- analytics
- status and badges
- audit log
- AI cron generation

The API process should enqueue work and serve client traffic. In production it
should run with `RUN_SCHEDULER=false` and `WORKER_MODE=external`.

### Worker Process

The worker process drains `execution_queue`.

Entry point:

```bash
cd backend
python scripts/run_worker.py
```

The worker claims queued job or pipeline work, delegates shell jobs to the runner
queue when configured, and persists execution results.

### Runner Process

The runner process drains `runner_tasks` and executes shell jobs.

Entry point:

```bash
cd backend
python scripts/run_runner.py
```

In Docker Compose, the runner is the only service that mounts
`/var/run/docker.sock`. This keeps Docker daemon access out of the API, worker,
and scheduler containers.

### Scheduler Process

The scheduler process loads enabled jobs from PostgreSQL and schedules them with
APScheduler.

Entry point:

```bash
cd backend
python scripts/run_scheduler.py
```

Production deployments should run one scheduler process per database.

## Data Storage

The application uses PostgreSQL directly through `psycopg2`. There is no ORM.

`backend/models/database.py` provides:

- `ThreadedConnectionPool` setup.
- Row mapping through `DBRow`.
- Compatibility helpers for `?` and named SQL parameters.
- Migration discovery and application from `backend/migrations`.

Important tables include:

- `users`
- `jobs`
- `executions`
- `pipelines`
- `pipeline_runs`
- `execution_queue`
- `runner_tasks`
- `execution_log_events`
- `process_heartbeats`
- `refresh_tokens`
- `token_blocklist`
- `api_keys`
- `invites`
- `password_reset_tokens`
- `audit_logs`
- `nodes`
- `ssh_credentials`
- `circuit_breakers`

## Job Execution Flow

Manual run flow:

1. Client calls `POST /api/jobs/<id>/run`.
2. API validates auth, permissions, job ownership, and request shape.
3. API enqueues work in `execution_queue`.
4. Worker claims the queue item.
5. Worker loads the job and runs the appropriate execution path.
6. Shell jobs are sent to the runner task queue when using the external runner
   model.
7. Execution output and status are written to PostgreSQL.
8. Live log events are emitted over Socket.IO and stored in
   `execution_log_events`.

Scheduled flow:

1. Scheduler loads enabled jobs.
2. APScheduler fires when a cron expression is due.
3. Scheduler enqueues the job into `execution_queue`.
4. Worker and runner process the job through the same execution path as manual
   runs.

## Security Model

Security-sensitive paths are documented in [SECURITY.md](../SECURITY.md) and
[SECURITY_MODEL.md](SECURITY_MODEL.md).

Key implemented boundaries:

- JWT access tokens and refresh-token sessions.
- API keys with hashed storage.
- Token blocklist and refresh-token revocation.
- Role-based permissions.
- Runtime guards in `backend/config.py`.
- Field encryption through `FIELD_ENCRYPT_KEY`.
- Command sanitizer for high-risk shell patterns.
- Docker-backed shell execution with resource limits.
- Docker socket access isolated to the runner service in Compose.
- WebSocket authentication with JWT/API-key revocation checks.
- Audit logging.

## Configuration Model

Configuration is environment-driven through `backend/config.py` and `.env`
loading from `python-dotenv`.

Important production settings:

- `DEBUG=false`
- `WORKER_MODE=external`
- `SHELL_RUNNER=docker`
- `RUN_SCHEDULER=false` on the API process
- `RUN_SCHEDULER=true` on exactly one scheduler process
- `COOKIE_SECURE=true` behind HTTPS
- strong unique `JWT_SECRET_KEY`
- configured `FIELD_ENCRYPT_KEY`

## Testing Architecture

Backend:

- `backend/tests/` contains pytest coverage for API flows, auth, jobs, queues,
  scheduler behavior, runtime boundaries, websocket security, backup, pipelines,
  SSH credentials, and worker resilience.

Frontend:

- `frontend/e2e/` contains Playwright tests.
- `frontend/playwright.config.js` starts the backend test server and Vite dev
  server for browser tests.

Operational checks:

- `backend/scripts/production_smoke_check.py`
- `backend/scripts/production_integration_check.py`
- `test_cronmanager.sh`

## Deployment Shapes

Supported deployment paths in the repository:

- Docker Compose through `docker-compose.yml`.
- Manual process split documented in `docs/DEPLOYMENT.md`.
- Single-host systemd/Nginx setup through `deploy.sh`.

The recommended production shape separates API, worker, runner, scheduler, and
PostgreSQL. Shell execution is the highest-risk boundary, so runner placement and
Docker daemon access should be reviewed before production use.

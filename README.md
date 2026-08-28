# cron-manager

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)](frontend/package.json)

`cron-manager` is a self-hosted web application for managing, scheduling, and monitoring jobs. It ships as a complete Docker Compose stack with a Flask REST API, React/Vite SPA frontend, PostgreSQL database, queue-backed worker, APScheduler daemon, Docker-sandboxed shell runner, live execution logs over Socket.IO/WebSockets, role-based access control, job pipelines, webhooks, backups, and optional AI-assisted cron expression generation.

Project docs:
- [docs/architecture.md](docs/architecture.md)
- [docs/api.md](docs/api.md)

---

## Quickstart (Docker Compose)

Deploy the complete application stack with **zero host dependencies** (no local PostgreSQL, Python, or Node.js required):

```bash
docker compose up -d
```

Or deploy directly via **Portainer Stacks** using `https://github.com/jeetjawale/cron-manager`.

Once started, open your browser:  
👉 **`http://localhost:5500`**

> **First-time setup:** The UI will prompt you to register the initial admin account. You must supply `INITIAL_ADMIN_BOOTSTRAP_TOKEN` in your environment or `.env` file. The very first registered user is automatically granted the `admin` role.

### Container Ports

| Service | Host Port | Description |
| :--- | :--- | :--- |
| Frontend (Nginx) | `5500` | React SPA — open this in your browser |
| Backend API | `5501` | Flask REST API + Socket.IO |
| PostgreSQL | `5502` | Database (for direct access / migrations) |

### Production Deployment with HTTPS

For production, use the TLS overlay to add automatic HTTPS via [Caddy](https://caddyserver.com/):

```bash
DOMAIN=cron.example.com docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d
```

Caddy will automatically provision a Let's Encrypt certificate for your domain. Set `DOMAIN` to your public hostname. For local testing, omit `DOMAIN` (defaults to `localhost` with a self-signed certificate).

---

## Features

- **Job Types**: Shell, HTTP, SSH, and TCP port-check jobs.
- **Cron Scheduling**: APScheduler-powered with live schedule reconciliation every 15 seconds.
- **Sandboxed Execution**: Shell jobs run in isolated Docker containers (`busybox:1.36.1`) with CPU, memory, and PID limits.
- **Real-Time Logs**: Socket.IO streaming of live command output during execution.
- **Pipelines & Dependencies**: Chain jobs with `depends_on` references or define multi-stage pipelines.
- **Remote Nodes**: Execute jobs on remote SSH servers via managed SSH key credentials.
- **SSH Credentials**: Store and reuse server-managed SSH private keys with fingerprint tracking.
- **Webhooks & API Keys**: Trigger jobs externally via webhook secrets or long-lived `cmk_...` API keys.
- **Role-Based Access Control**: Three roles — `admin`, `manager`, and `user` — with granular permission scopes.
- **Audit Logs**: Every create, update, delete, and run action is logged with actor and timestamp.
- **Notifications**: On-fail and on-recovery alerts via SMTP email or Telegram.
- **Backups**: Full JSON export/import of job definitions.
- **AI Cron Helper**: Optional `ANTHROPIC_API_KEY` enables natural-language cron expression generation via `/api/ai/cron`.

---

## Architecture Overview

Six containerized services managed by `docker-compose.yml`:

| Service | Role |
| :--- | :--- |
| `frontend` | React 19 SPA served by Nginx on port `5500`. Proxies `/api` and `/socket.io` to the API. |
| `api` | Flask control plane — REST routes, authentication, RBAC, Socket.IO server. Port `5501`. |
| `worker` | Background queue worker that drains `execution_queue` and runs HTTP, SSH, and port-check jobs. |
| `scheduler` | APScheduler process; acquires a PostgreSQL advisory lock (leader election) and enqueues due cron jobs. |
| `runner` | Sandboxed shell executor; the **only** service with access to `/var/run/docker.sock`. |
| `postgres` | PostgreSQL 18 with volume persistence on port `5502`. |

```text
cron-manager/
├── backend/
│   ├── app.py                 # Flask app, blueprints, Socket.IO handlers
│   ├── config.py              # Environment configuration and runtime guards
│   ├── entrypoint.sh          # Automatic migration entrypoint
│   ├── migrations/            # Numbered SQL migration scripts (0001–0010)
│   ├── models/
│   │   └── database.py        # psycopg2 connection pool
│   ├── routes/                # Flask blueprints (auth, jobs, executions, etc.)
│   ├── scripts/               # Process entrypoints (worker, scheduler, runner)
│   ├── services/              # Domain logic and shared utilities
│   └── tests/                 # pytest test suite
├── frontend/
│   ├── src/
│   │   ├── components/        # Shared UI components
│   │   ├── context/           # AuthContext, ToastContext
│   │   ├── hooks/             # Custom React hooks
│   │   ├── pages/             # Route-level page components
│   │   └── api.js             # Centralized API client
│   ├── e2e/                   # Playwright end-to-end tests
│   ├── Dockerfile             # Multi-stage Nginx build
│   └── vite.config.js
├── docs/
│   ├── api.md                 # Full REST and Socket.IO API reference
│   └── architecture.md        # System architecture with diagrams and data model
└── docker-compose.yml
```

---

## Usage Examples

All examples below use the default Docker Compose port (`5501`).

**Register the initial admin** (requires `INITIAL_ADMIN_BOOTSTRAP_TOKEN`):

```bash
curl -X POST http://localhost:5501/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!","bootstrap_token":"<your-token>"}'
```

**Log in and get an access token**:

```bash
curl -X POST http://localhost:5501/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!"}'
```

**Check API health** (no auth required):

```bash
curl http://localhost:5501/api/health
```

**Create a shell job** (runs every 5 minutes):

```bash
curl -X POST http://localhost:5501/api/jobs/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"name":"hello-world","command":"echo Hello","cron_expr":"*/5 * * * *","job_type":"shell"}'
```

**Trigger a job immediately**:

```bash
curl -X POST http://localhost:5501/api/jobs/<id>/run \
  -H "Authorization: Bearer <token>"
```

**Export all job definitions** (backup):

```bash
curl http://localhost:5501/api/backup/export \
  -H "Authorization: Bearer <token>" \
  -o jobs-backup.json
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in at minimum the **Required** fields before running in production.

### Core / Required

| Variable | Description | Default |
| :--- | :--- | :--- |
| `DATABASE_URL` | PostgreSQL connection URL | _(required)_ |
| `JWT_SECRET_KEY` | JWT signing secret — **change in production** (32+ chars) | Insecure fallback |
| `FIELD_ENCRYPT_KEY` | AES encryption key for sensitive stored fields (SSH keys, env vars) — **change in production** (32+ chars) | Insecure fallback |
| `INITIAL_ADMIN_BOOTSTRAP_TOKEN` | Required to register the very first admin account | _(empty = disabled)_ |

### Database (Docker Compose)

| Variable | Description | Default |
| :--- | :--- | :--- |
| `POSTGRES_DB` | PostgreSQL database name | `cronmanager` |
| `POSTGRES_USER` | PostgreSQL username | `cronmanager` |
| `POSTGRES_PASSWORD` | PostgreSQL password | `cronmanager@123` |
| `DB_POOL_MIN` | psycopg2 pool minimum connections | `2` |
| `DB_POOL_MAX` | psycopg2 pool maximum connections | `20` |

### Server & CORS

| Variable | Description | Default |
| :--- | :--- | :--- |
| `PORT` | Flask API listen port | `5000` |
| `DEBUG` | Debug mode — `false` in production | `true` |
| `FRONTEND_URL` | CORS origin allowed by Flask-CORS and Socket.IO | `http://localhost:5173` |

### Auth, Sessions & Cookies

| Variable | Description | Default |
| :--- | :--- | :--- |
| `JWT_ACCESS_TOKEN_MINUTES` | Access token lifetime in minutes | `15` |
| `REFRESH_TOKEN_DAYS` | Refresh token lifetime in days | `30` |
| `REFRESH_TOKEN_COOKIE_NAME` | Refresh token HTTP-only cookie name | `cm_refresh_token` |
| `COOKIE_SECURE` | Set secure flag on cookies — **must be `true` behind HTTPS** | `false` in debug |
| `PASSWORD_RESET_DEBUG_TOKENS` | Expose reset tokens in API responses (dev only) | Follows `DEBUG` |

### Execution & Scheduling

| Variable | Description | Default |
| :--- | :--- | :--- |
| `WORKER_MODE` | `external` (separate process) or `inline` (dev only) | `external` |
| `WORKER_POLL_SECONDS` | Worker queue polling interval | `1.0` |
| `RUN_SCHEDULER` | Enable APScheduler in this process | `true` |
| `SCHEDULER_SYNC_SECONDS` | Scheduler database sync interval | `15` |
| `RUNNER_POLL_SECONDS` | Runner task polling interval | `1.0` |
| `RUNNER_TASK_TIMEOUT_GRACE_SECONDS` | Grace period before force-killing runner tasks | `15` |
| `PROCESS_STALE_JOB_THRESHOLD_SECONDS` | Threshold for marking a running job as stale | `3600` |
| `PROCESS_HEARTBEAT_SECONDS` | How often each service writes its heartbeat | `5` |
| `PROCESS_STALE_SECONDS` | Heartbeat freshness window for health checks | `20` |
| `LOG_RETENTION_DAYS` | Execution log retention period | `30` |

### Docker Sandbox (Shell Jobs)

| Variable | Description | Default |
| :--- | :--- | :--- |
| `SHELL_RUNNER` | `docker` for production; `local` only in trusted dev | `docker` |
| `DOCKER_SANDBOX_IMAGE` | Base image for sandboxed shell execution | `busybox:1.36.1` |
| `DOCKER_SANDBOX_CPUS` | CPU limit per sandbox container | `1.0` |
| `DOCKER_SANDBOX_MEMORY` | Memory limit per sandbox container | `256m` |
| `DOCKER_SANDBOX_PIDS_LIMIT` | PID limit per sandbox container | `128` |
| `DOCKER_SANDBOX_TMPFS_SIZE` | tmpfs size per sandbox container | `64m` |
| `SKIP_SANDBOX_WARMUP` | Skip sandbox warmup at startup (testing only) | `false` |

### SSH

| Variable | Description | Default |
| :--- | :--- | :--- |
| `SSH_KEY_ROOT` | Restrict `ssh_key_path` usage to this directory | _(empty = unrestricted)_ |

### Notifications

| Variable | Description | Default |
| :--- | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token for job failure alerts | _(disabled)_ |
| `TELEGRAM_CHAT_ID` | Telegram chat ID to deliver alerts to | _(disabled)_ |
| `SMTP_HOST` | SMTP server hostname | _(disabled)_ |
| `SMTP_PORT` | SMTP server port | `587` |
| `SMTP_USER` | SMTP username | _(disabled)_ |
| `SMTP_PASS` | SMTP password | _(disabled)_ |
| `SMTP_TO` | Alert recipient email address | _(disabled)_ |

### Optional Integrations

| Variable | Description | Default |
| :--- | :--- | :--- |
| `AI_PROVIDER` | Preferred AI provider (`auto`, `openai`, `anthropic`, `gemini`) | `auto` |
| `OPENAI_API_KEY` | OpenAI API key for `/api/ai/cron` (uses `gpt-4o-mini`) | _(disabled)_ |
| `ANTHROPIC_API_KEY` | Anthropic API key for `/api/ai/cron` (uses `claude-3-5-sonnet`) | _(disabled)_ |
| `GEMINI_API_KEY` | Google Gemini API key for `/api/ai/cron` (uses `gemini-2.0-flash`) | _(disabled)_ |

---

## Local Development (Without Docker)

For manual local development without Docker:

```bash
# Install backend dependencies
make backend-install

# Install frontend dependencies
make frontend-install

# Apply database migrations
export DATABASE_URL=postgresql://cronmanager:cronmanager@123@localhost:5432/cronmanager
make db-migrate

# Start backend (inline worker, local shell runner — dev mode)
make backend-dev

# Start frontend dev server (separate terminal)
make frontend-dev
```

The frontend dev server runs at `http://localhost:5173` and proxies `/api` and `/socket.io` to the backend.

---

## Testing

```bash
# Python unit and integration tests (requires a dedicated test DB)
export TEST_DATABASE_URL=postgresql://cronmanager:example@localhost:5432/cronmanager_test
make test-py-local

# Bash smoke tests against a running backend
make test-bash BASE_URL=http://localhost:5000

# Playwright E2E tests
cd frontend && npx playwright test
```

> **Warning:** The pytest suite drops and recreates the target schema before each run. Always use `TEST_DATABASE_URL`, never your production `DATABASE_URL`.

---

## License

This project is licensed under the [MIT License](LICENSE).

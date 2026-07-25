# cron-manager

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)](frontend/package.json)

`cron-manager` is a self-hosted web application for managing, scheduling, and monitoring jobs. The repository contains a Flask API, a React/Vite frontend, PostgreSQL migrations, a queue-backed worker, an APScheduler daemon, a Docker-sandboxed runner process for shell execution, live execution logs over WebSockets, role-based access control, pipelines, webhooks, backups, and optional AI-assisted cron expression generation.

Project docs:
- [docs/architecture.md](docs/architecture.md)
- [docs/api.md](docs/api.md)

---

## Quickstart (Zero-CLI / Portainer / Docker Compose)

Deploy the complete application stack with **zero host dependencies** (no local PostgreSQL, Python, or Node.js required):

```bash
docker compose up -d
```

Or deploy directly via **Portainer Stacks** using `https://github.com/jeetjawale/cron-manager`.

Once started, open your browser:
👉 **`http://localhost:5500`**

### Default Container Ports:
- **Frontend App**: `http://localhost:5500`
- **Backend API**: `http://localhost:5501`
- **PostgreSQL**: `localhost:5502`

---

## Features

- **Job Types**: Shell, HTTP, SSH, and TCP Port-check jobs.
- **Cron Scheduling**: Powered by APScheduler with live schedule reconciliation.
- **Sandboxed Execution**: Isolated Docker-backed shell execution runner.
- **Real-Time Logs**: Socket.IO stream of live command execution outputs.
- **Pipelines & Dependencies**: Chain jobs using `depends_on` or pipeline stages.
- **Credentials & Nodes**: Server-managed SSH keys, remote node execution, and encrypted storage.
- **Webhooks & API Keys**: Trigger jobs externally via webhooks or API keys (`cmk_...`).
- **Security & Access**: User registration, JWT sessions, role-based permissions (`admin`, `manager`, `user`), and audit logs.
- **Backups & AI**: Full JSON job import/export backup and optional AI cron expression generation.

---

## Architecture

The application is split into 6 containerized services managed by `docker-compose.yml`:

- **`frontend`**: React SPA served by Nginx on port `5500`.
- **`api`**: Flask control plane serving REST routes and Socket.IO on port `5501`.
- **`worker`**: Background queue worker processing executions.
- **`scheduler`**: APScheduler process monitoring cron triggers.
- **`runner`**: Sandboxed shell job executor (mounts `/var/run/docker.sock`).
- **`postgres`**: PostgreSQL 18 database with volume persistence on port `5502`.

```text
cron-manager/
├── backend/
│   ├── app.py                 # Flask app, blueprints, Socket.IO
│   ├── config.py              # Environment configuration & runtime guards
│   ├── entrypoint.sh          # Automatic database migration entrypoint
│   ├── migrations/            # SQL migration scripts
│   ├── models/                # psycopg2 database models
│   ├── routes/                # API blueprints
│   ├── scripts/               # Worker, runner, scheduler entrypoints
│   └── services/              # Domain logic
├── frontend/
│   ├── src/                   # React app (components, pages, context)
│   ├── Dockerfile             # Multi-stage Nginx build
│   └── vite.config.js         # Vite configuration
├── docs/
│   ├── api.md
│   └── architecture.md
└── docker-compose.yml
```

---

## Usage Examples

Register the first user (automatically assigned the `admin` role):

```bash
curl -X POST http://localhost:5501/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!"}'
```

Log in and get JWT access token:

```bash
curl -X POST http://localhost:5501/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!"}'
```

Check API health:

```bash
curl http://localhost:5501/api/health
```

---

## Environment Variables

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `POSTGRES_USER` | PostgreSQL user | `cronmanager` |
| `POSTGRES_PASSWORD` | PostgreSQL password | `cronmanager@123` |
| `POSTGRES_DB` | PostgreSQL database | `cronmanager` |
| `DATABASE_URL` | PostgreSQL connection URL | `postgresql://cronmanager:cronmanager@123@postgres:5432/cronmanager` |
| `JWT_SECRET_KEY` | JWT signing key | Auto-generated fallback key |
| `FIELD_ENCRYPT_KEY` | Stored field encryption key | Auto-generated fallback key |
| `FRONTEND_URL` | CORS allowed frontend URL | `http://localhost:5500` |
| `ANTHROPIC_API_KEY` | Optional key for AI cron generation | `sk-ant-...` |

---

## Local Development (Without Docker)

For manual local development:

```bash
# Install dependencies
make backend-install
make frontend-install

# Run migrations
export DATABASE_URL=postgresql://cronmanager:cronmanager@123@localhost:5432/cronmanager
make db-migrate

# Start local dev servers
make backend-dev
make frontend-dev
```

---

## License

This project is licensed under the [MIT License](LICENSE).

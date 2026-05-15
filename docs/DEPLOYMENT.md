# Deployment Guide

CronManager is currently best suited for self-hosted internal deployments where the operator controls the host, Docker access, PostgreSQL, and network perimeter.

This guide documents the production shape the repo supports today. It is intentionally narrower than "generic cloud deployment" guidance.

## Supported Runtime Shape

Recommended process split:

1. PostgreSQL
2. API process
3. Worker process
4. Runner process
5. Scheduler process
6. Reverse proxy / TLS terminator

Recommended runtime settings:

- `DEBUG=false`
- `WORKER_MODE=external`
- `SHELL_RUNNER=docker`
- `COOKIE_SECURE=true`
- `RUN_SCHEDULER=false` on the API process
- `RUN_SCHEDULER=true` only on one dedicated scheduler process if you are actively using scheduled jobs

Notes:

- The API should enqueue work only.
- The worker should drain the execution queue as a separate process.
- The runner should execute shell jobs as a separate process role.
- The scheduler uses a PostgreSQL session-level advisory lock before starting the APScheduler engine. Running one scheduler process per database is still the simplest operational shape; multiple scheduler processes can stand by for failover, but they must all point at the same PostgreSQL database and you should verify leader election in your environment.
- The dedicated scheduler now reconciles enabled jobs from PostgreSQL on a recurring interval, so newly created or edited jobs can be picked up without restarting the scheduler process.
- Shell execution still relies on Docker daemon access. Read [docs/SECURITY_MODEL.md](SECURITY_MODEL.md) before exposing shell jobs to untrusted users.

## Required Secrets

Set these before production use:

- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `FIELD_ENCRYPT_KEY`

Guidance:

- Use unique random values, not placeholders from `.env.example` or `docker-compose.yml`.
- Keep secrets outside version control.
- Store them in your process manager, container runtime, or secret manager.
- `FIELD_ENCRYPT_KEY` must be configured before storing SSH passwords, node passwords, or non-empty job environment variables.

Example secret generation:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## Reverse Proxy And HTTPS

CronManager should sit behind HTTPS before you expose browser access to real users.

Minimum expectations:

- terminate TLS at a reverse proxy
- forward `Host`, `X-Forwarded-For`, and `X-Forwarded-Proto`
- allow WebSocket upgrades for `/socket.io`
- set `COOKIE_SECURE=true`
- restrict direct backend port exposure to trusted networks

The included `deploy.sh` is a convenience script for simple single-host setups. It should not be treated as the authoritative production standard because it:

- provisions API, worker, runner, and scheduler as separate systemd services on one host
- assumes a local Nginx + systemd topology
- does not manage secret rotation, backup policy, or rollout/rollback safety

## Docker Compose

The repo includes a `docker-compose.yml` that is useful as a self-hosted starting point.

Before using it beyond local evaluation:

1. Replace the placeholder `JWT_SECRET_KEY` and `FIELD_ENCRYPT_KEY`.
2. Put the stack behind HTTPS.
3. Change `COOKIE_SECURE` to `true`.
4. Review Docker socket exposure carefully.
5. The Docker socket is mounted ONLY on the runner service for shell job execution.
6. API, worker, and scheduler do NOT have Docker socket access.
7. Treat the runner host as high trust since it can execute arbitrary shell commands.

Suggested boot sequence:

```bash
make compose-build
make compose-up
make compose-migrate
```

Suggested validation:

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make test-prod-smoke
```

`make test-prod-smoke` validates the guarded production runtime shape and health endpoint. It does not prove full worker or shell-execution correctness under hardened production topology.

For a deeper multi-process check, you can run:

```bash
export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
make test-prod-integration
```

Notes:

- `make test-prod-integration` is destructive to the target test database.
- It starts dedicated API, worker, runner, and scheduler subprocesses and verifies both manual execution and scheduler-driven enqueue.
- By default it uses `PROD_TEST_SHELL_RUNNER=local` so it can run in environments without Docker. Set `PROD_TEST_SHELL_RUNNER=docker` if you want to validate the Docker-backed shell path too.

## Manual Process Deployment

If you are not using Compose, the backend processes can be run separately.

Apply migrations:

```bash
cd backend
venv/bin/python scripts/run_migrations.py
```

Run API:

```bash
cd backend
DEBUG=false WORKER_MODE=external RUN_SCHEDULER=false SHELL_RUNNER=docker COOKIE_SECURE=true venv/bin/python app.py
```

Run worker:

```bash
cd backend
DEBUG=false WORKER_MODE=external SHELL_RUNNER=docker venv/bin/python scripts/run_worker.py
```

Run runner:

```bash
cd backend
DEBUG=false WORKER_MODE=external SHELL_RUNNER=docker venv/bin/python scripts/run_runner.py
```

Run scheduler:

```bash
cd backend
DEBUG=false RUN_SCHEDULER=true WORKER_MODE=external SHELL_RUNNER=docker venv/bin/python scripts/run_scheduler.py
```

Operational notes:

- Keep API, worker, runner, and scheduler on the same version during upgrades.
- Point all processes at the same PostgreSQL database.
- Prefer one scheduler process per database unless you intentionally run standby scheduler processes and have verified PostgreSQL advisory-lock leader election in your environment.
- If shell jobs are enabled, any process that can execute them should be treated as privileged infrastructure.

## Backup And Restore

CronManager has two different backup scopes:

1. PostgreSQL backup for full recovery
2. Application job export/import for selected job definitions

Use PostgreSQL backup for disaster recovery. The `/api/backup/export` endpoint is useful for moving job definitions, but it is not a complete system backup.

### Full database backup

Example:

```bash
pg_dump "$DATABASE_URL" > cronmanager-$(date +%F).sql
```

Include, at minimum, your database dumps and the secrets needed to decrypt or validate data:

- `JWT_SECRET_KEY`
- `FIELD_ENCRYPT_KEY`
- any SMTP, Telegram, or AI provider credentials you expect to keep using after restore

### Restore procedure

High-level restore sequence:

1. Stop API, worker, runner, and scheduler.
2. Restore the PostgreSQL database.
3. Reconfigure the exact production secrets, especially `FIELD_ENCRYPT_KEY`.
4. Run migrations to ensure schema is current.
5. Start API, worker, runner, and scheduler.
6. Run the production smoke check and verify login, queue execution, and scheduled jobs.

If `FIELD_ENCRYPT_KEY` changes and old encrypted values still exist, those sensitive values will no longer decrypt correctly. Treat that key as part of your backup set.

### Job export/import

The `/api/backup/export` and `/api/backup/import` endpoints are appropriate for moving job definitions between environments or for operator review workflows.

Current import behavior:

- imported jobs are assigned to the importing user
- imported jobs start disabled
- imported jobs are not a full snapshot of users, sessions, audit history, or runtime state

## Upgrade Procedure

Suggested upgrade sequence:

1. Review the diff, migrations, and configuration changes.
2. Take a PostgreSQL backup.
3. Stop the worker, runner, and scheduler first.
4. Stop the API.
5. Deploy the new code and dependencies.
6. Run migrations.
7. Start API, worker, runner, and scheduler on the new version.
8. Run `make test-prod-smoke` or the equivalent environment-specific smoke check.
9. Verify login, one manual job run, and scheduled enqueue behavior.

If a release introduces new required configuration such as stronger guards or new secrets, set those before restarting production processes.

## Secret Rotation

Secret rotation should be planned, not improvised.

### `JWT_SECRET_KEY`

Rotating `JWT_SECRET_KEY` invalidates existing JWT-based auth flows and refresh-token-derived sessions. Expect users to log in again.

Recommended sequence:

1. Announce the maintenance window.
2. Stop API traffic or enter a short maintenance window.
3. Update `JWT_SECRET_KEY` consistently across all backend processes.
4. Restart API, worker, runner, and scheduler.
5. Verify login and protected routes.

### `FIELD_ENCRYPT_KEY`

Rotating `FIELD_ENCRYPT_KEY` is more sensitive because stored encrypted data depends on it.

Today, safe rotation requires planned data migration or re-entry of encrypted values. Do not rotate it casually.

Before changing it:

1. Inventory records that store encrypted values.
2. Back up the database.
3. Decide whether you will migrate ciphertext in place or require operators to re-enter secrets.
4. Validate the plan in a staging copy first.

Until a first-class key-rotation workflow exists, the safest posture is to treat `FIELD_ENCRYPT_KEY` as a long-lived protected secret.

## Runner Trust Boundary

Shell execution is the largest operational risk in the system.

**Docker Socket Isolation (SEC-001 fix):**

The docker-compose.yml mounts `/var/run/docker.sock` ONLY on the runner service. The API, worker, and scheduler services do NOT have Docker socket access. This limits the attack surface:

- **API** - No Docker access; handles HTTP requests, auth, job scheduling
- **Worker** - No Docker access; orchestrates job execution via database queue
- **Scheduler** - No Docker access; manages APScheduler triggers
- **Runner** - Has Docker socket; executes shell jobs in sandboxed containers

**Deployment guidance:**

- Deploy the runner on a separate host from the API for defense in depth
- Restrict who can create or edit shell jobs
- Treat the runner as privileged infrastructure
- Document internally that shell jobs may affect systems outside CronManager

The Docker sandbox lowers per-job exposure (drops capabilities, no network, resource limits), but the runner host still requires careful access control.

## Operational Checklist

Before calling a deployment production-ready, confirm:

- `DEBUG=false`
- `WORKER_MODE=external`
- `SHELL_RUNNER=docker`
- `COOKIE_SECURE=true`
- strong unique `JWT_SECRET_KEY`
- configured `FIELD_ENCRYPT_KEY`
- HTTPS is enabled
- PostgreSQL backups are tested
- API, worker, runner, and scheduler are separate managed processes
- logs and restarts are handled by your process supervisor
- operators understand the Docker trust boundary

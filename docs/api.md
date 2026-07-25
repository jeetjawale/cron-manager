# API Documentation

This document is the complete reference for the `cron-manager` REST API and Socket.IO events, reflecting the routes in `backend/routes/` and `backend/app.py`.

The API is JSON-oriented unless otherwise noted. Authentication uses JWT bearer tokens or `cmk_...` API keys on routes decorated with `@auth_required()`.

---

## Base URL

| Environment | URL |
| :--- | :--- |
| Docker Compose (default) | `http://localhost:5501` |
| Local dev (no Docker) | `http://localhost:5000` (or `$PORT`) |

The React frontend proxies `/api` and `/socket.io` to the backend, so from the browser all requests go to the same origin as the frontend (`http://localhost:5500` in Docker Compose).

---

## Authentication

### JWT (recommended for sessions)

Authenticate via `POST /api/auth/login` to receive a short-lived **access token** (default 15 min) and an HTTP-only **refresh token** cookie (default 30 days). Include the access token on every subsequent request:

```http
Authorization: Bearer <jwt_access_token>
```

When the access token expires, call `POST /api/auth/refresh` (the cookie is sent automatically) to rotate the session and receive a new access token.

### API Keys

Long-lived `cmk_...` keys for programmatic or webhook use. Accepted as:

```http
Authorization: Bearer cmk_...
X-API-Key: cmk_...
```

API keys can be scoped to a subset of role permissions at creation time.

---

## Role-Based Access Control

Three roles are available. Every role includes all permissions of the row above it.

| Permission | `user` | `manager` | `admin` |
| :--- | :---: | :---: | :---: |
| `view_own_jobs` | ✓ | ✓ | ✓ |
| `create_jobs` | ✓ | ✓ | ✓ |
| `edit_jobs` | ✓ | ✓ | ✓ |
| `delete_jobs` | ✓ | ✓ | ✓ |
| `manage_pipelines` | ✓ | ✓ | ✓ |
| `manage_webhooks` | ✓ | ✓ | ✓ |
| `view_all_jobs` | — | ✓ | ✓ |
| `view_analytics` | — | ✓ | ✓ |
| `view_audit_log` | — | ✓ | ✓ |
| `backup_restore` | — | — | ✓ |
| `manage_users` | — | — | ✓ |

**Visibility scope:** `user` can only read and modify their own jobs, pipelines, nodes, and SSH credentials. `manager` and `admin` have cross-user visibility.

---

## Rate Limiting

| Endpoint / Action | Limit | Window | Lockout |
| :--- | :--- | :--- | :--- |
| `POST /api/auth/login` | 5 attempts per IP | 5 minutes | 15 minutes |
| `POST /api/jobs/bulk` | 20 requests per user | 60 seconds | Rejected with `429` |
| Bulk action IDs | Max 1000 IDs per request | — | `400` if exceeded |

---

## Common Status Codes

| Status | Meaning |
| :--- | :--- |
| `200` | Request succeeded |
| `201` | Resource created |
| `202` | Accepted (async work enqueued) |
| `400` | Invalid request body, query, or configuration |
| `401` | Missing or invalid authentication |
| `403` | Authenticated but not permitted |
| `404` | Resource not found |
| `409` | Conflict (e.g. job already running, duplicate username) |
| `429` | Rate limit exceeded |
| `500` | Server error |
| `503` | Health check degraded or dependency unavailable |

---

## Health & Metrics

### `GET /api/health`

Returns service health, database status, uptime, queue depths, runner task counts, and heartbeat status for all background processes.

**Auth:** not required.

**Response `200`:**

```json
{
  "status": "ok",
  "database": "ok",
  "uptime_seconds": 3600,
  "scheduler_enabled": true,
  "scheduler_running": true,
  "queue": {
    "pending": 0,
    "running": 1,
    "runner_pending": 0,
    "runner_running": 1,
    "oldest_pending_seconds": 0,
    "oldest_runner_pending_seconds": 0
  },
  "services": {
    "api": 1,
    "worker": 1,
    "scheduler": 1,
    "runner": 1
  },
  "stale_services": []
}
```

Returns `503` when the database is unreachable. `stale_services` lists process names whose heartbeat has not been updated within `PROCESS_STALE_SECONDS`.

### `GET /api/metrics`

Returns aggregate counts across jobs, executions, queue, runner, pipelines, and heartbeats.

**Auth:** required. Requires `view_analytics` permission.

**Response `200`:**

```json
{
  "jobs_total": 42,
  "executions_total": 1500,
  "failed_last_24h": 3,
  "queue_pending": 0,
  "queue_running": 1,
  "queue_oldest_pending_seconds": 0,
  "pipeline_runs_last_24h": 5,
  "runner_tasks_pending": 0,
  "runner_tasks_running": 1,
  "runner_tasks_oldest_pending_seconds": 0,
  "worker_heartbeats": 1,
  "scheduler_heartbeats": 1,
  "runner_heartbeats": 1
}
```

---

## Auth & Account

All routes registered under `/api/auth`.

### Registration & Login

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/register` | None | Register a new user |
| `POST` | `/login` | None | Authenticate and start a session |
| `POST` | `/refresh` | Cookie | Rotate the refresh-token session; issue a new access token |
| `POST` | `/logout` | Required | Revoke the refresh token and clear the cookie |
| `GET` | `/me` | Required | Return current user profile and permissions |

**`POST /register` body:**

```json
{
  "username": "alice",
  "password": "SecurePass1!",
  "bootstrap_token": "<INITIAL_ADMIN_BOOTSTRAP_TOKEN>",
  "invite_token": "<invite-token>"
}
```

- The **first registered user** requires `bootstrap_token` matching `INITIAL_ADMIN_BOOTSTRAP_TOKEN` and receives the `admin` role.
- Subsequent users require a valid `invite_token` (admin-issued) that encodes the assigned role. Inviteless open registration is disabled unless configured.

**`POST /login` body:**

```json
{ "username": "alice", "password": "SecurePass1!" }
```

**`POST /login` response `200`:**

```json
{
  "token": "<jwt_access_token>",
  "username": "alice",
  "role": "admin",
  "permissions": ["view_own_jobs", "create_jobs", "..."],
  "onboarded": false
}
```

A `Set-Cookie: cm_refresh_token=...` header is also returned (HTTP-only, path `/api/auth`).

**Password policy** (enforced by `services/security.py`): minimum 8 characters, must not be a common password.

---

### User Management (admin only)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/users` | Required (`manage_users`) | List all users |
| `PUT` | `/users/<uid>/role` | Required (`manage_users`) | Update a user's role |
| `DELETE` | `/users/<uid>` | Required (`manage_users`) | Delete a user |

---

### Invites (admin only)

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/invites` | Required (`manage_users`) | List active invites |
| `POST` | `/invites` | Required (`manage_users`) | Create an invite token |
| `DELETE` | `/invites/<invite_id>` | Required (`manage_users`) | Revoke an invite |

**`POST /invites` body:**

```json
{ "role": "manager", "email": "bob@example.com", "note": "Ops team" }
```

---

### API Keys

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api-keys` | Required | List current user's API keys |
| `POST` | `/api-keys` | Required | Create a new API key |
| `DELETE` | `/api-keys/<key_id>` | Required | Revoke an API key |

Created keys are prefixed with `cmk_`. The full key is returned only once at creation.

---

### Sessions

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/sessions` | Required | List current user's refresh-token sessions |
| `DELETE` | `/sessions/<session_id>` | Required | Revoke a session |

---

### Passwords

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/password/change` | Required | Change current user's password |
| `POST` | `/password-reset/request` | None | Request a password reset token |
| `POST` | `/password-reset/confirm` | None | Confirm reset token and set new password |
| `POST` | `/users/<uid>/password-reset` | Required (`manage_users`) | Admin-issued password reset |

---

### Notifications

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/me/notifications` | Required | Get current user's notification settings |
| `PUT` | `/me/notifications` | Required | Update notification settings (email, Telegram chat ID) |

---

### Onboarding

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/onboarding/complete` | Required | Mark current user's onboarding complete |
| `POST` | `/onboarding/reset/<uid>` | Required (`manage_users`) | Reset a user's onboarding state |
| `GET` | `/permissions` | Required | Return role permission information |

---

## Jobs

All routes registered under `/api/jobs`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Required | List jobs visible to the current user |
| `POST` | `/` | Required (`create_jobs`) | Create a job |
| `PUT` | `/<jid>` | Required (`edit_jobs`) | Update a job |
| `DELETE` | `/<jid>` | Required (`delete_jobs`) | Delete a job |
| `POST` | `/<jid>/toggle` | Required (`edit_jobs`) | Toggle enabled/disabled state |
| `POST` | `/<jid>/run` | Required (`edit_jobs`) | Enqueue or run a job immediately |
| `POST` | `/<jid>/cancel` | Required (`edit_jobs`) | Request cancellation for a running/queued job |
| `POST` | `/bulk` | Required | Perform a bulk action on multiple jobs |
| `GET` | `/tags` | Required | List all unique tags visible to the current user |
| `POST` | `/check-command` | Required | Validate and sanitize a shell command |

### Query Parameters

**`GET /api/jobs/`**

| Parameter | Type | Description |
| :--- | :--- | :--- |
| `tag` | string | Filter to jobs that include this tag |

### Job Object

```json
{
  "id": 1,
  "name": "backup-db",
  "job_type": "shell",
  "command": "pg_dump mydb > /tmp/mydb.sql",
  "cron_expr": "0 2 * * *",
  "enabled": 1,
  "timeout_seconds": 300,
  "retry_count": 2,
  "retry_delay": 60,
  "tags": ["backup", "db"],
  "env_vars": {},
  "notify_on_fail": 1,
  "notify_on_recover": 0,
  "depends_on": null,
  "node_id": null,
  "ssh_credential_id": null,
  "last_status": "success",
  "owner_username": "alice",
  "created_at": "2026-07-01T00:00:00Z"
}
```

**`job_type` values:**

| Type | Required fields | Description |
| :--- | :--- | :--- |
| `shell` | `command` | Runs in a Docker-sandboxed container (or locally in dev) |
| `http` | `http_url`, `http_method` | Makes an HTTP request; optionally `http_headers`, `http_body` |
| `ssh` | `ssh_host`, `ssh_user`, `command` | Runs a command on a remote host via SSH |
| `port` | `ssh_host`, `ssh_port` | TCP port-reachability probe |

### Run a Job

**`POST /api/jobs/<jid>/run`**

| Query param | Value | Behavior |
| :--- | :--- | :--- |
| _(none)_ | — | Async: enqueues and returns `202` with `{queue_id}` |
| `wait=1` | `1` | Sync: blocks until execution completes and returns the execution result |

**Async response `200`:**

```json
{ "status": "queued", "job_id": 1, "queue_id": 42 }
```

**Sync response `200`** (with `?wait=1`):

```json
{
  "exit_code": 0,
  "stdout": "Hello World\n",
  "stderr": "",
  "started_at": "2026-07-25T10:00:00Z",
  "ended_at": "2026-07-25T10:00:01Z"
}
```

Returns `409` if the job is already running when called synchronously.

### Bulk Action

**`POST /api/jobs/bulk`** — rate limited: 20 requests / 60 s per user; max 1000 IDs per request.

```json
{
  "action": "enable",
  "ids": [1, 2, 3]
}
```

Actions: `enable`, `disable`, `delete`.

**Response `200`:**

```json
{ "success": true, "affected": 3, "action": "enable" }
```

### Command Check

**`POST /api/jobs/check-command`**

```json
{ "command": "echo hello; rm -rf /" }
```

**Response `200`:**

```json
{
  "safe": false,
  "reason": "Potentially destructive command detected",
  "warnings": []
}
```

---

## Executions

All routes registered under `/api/executions`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Required | Search and list executions |
| `GET` | `/job/<job_id>` | Required | List executions for a specific job (latest 50) |
| `GET` | `/job/<job_id>/live` | Required | List stored live log events for a job |

### Query Parameters

**`GET /api/executions/`**

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `q` | string | — | Full-text search across job name, stdout, stderr |
| `job_id` | integer | — | Filter to a specific job |
| `status` | `pass` \| `fail` | — | Filter by exit code (`0` = pass, non-zero = fail) |
| `limit` | integer | `100` | Max results (hard capped at `500`) |

**`GET /api/executions/job/<job_id>/live`**

| Parameter | Type | Description |
| :--- | :--- | :--- |
| `since_id` | integer | Return only events with `id > since_id` (for polling) |
| `queue_id` | integer | Filter to a specific queue entry |

Live log events are also delivered in real time over Socket.IO (see below).

---

## Pipelines

All routes registered under `/api/pipelines`. Requires `manage_pipelines` permission.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Required | List pipelines visible to the current user |
| `POST` | `/` | Required | Create a pipeline |
| `PUT` | `/<pid>` | Required | Update a pipeline |
| `DELETE` | `/<pid>` | Required | Delete a pipeline |
| `POST` | `/<pid>/run` | Required | Enqueue a pipeline run |
| `GET` | `/<pid>/runs` | Required | List runs for a pipeline |
| `POST` | `/runs/<run_id>/cancel` | Required | Cancel a pipeline run |

**Pipeline body:**

```json
{
  "name": "nightly-pipeline",
  "enabled": 1,
  "steps": [
    { "job_id": 1 },
    { "job_id": 2 },
    { "job_id": 3 }
  ]
}
```

Pipeline steps are executed sequentially; the run aborts on the first step failure.

---

## Nodes

All routes registered under `/api/nodes`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Required | List nodes visible to the current user |
| `POST` | `/` | Required | Create a node |
| `PUT` | `/<nid>` | Required | Update a node |
| `DELETE` | `/<nid>` | Required | Delete a node |
| `POST` | `/<nid>/test` | Required | Test SSH connectivity to a node |

**Node body:**

```json
{
  "name": "prod-server-1",
  "host": "10.0.1.5",
  "port": 22,
  "username": "deploy",
  "ssh_credential_id": 3
}
```

Nodes can reference a stored SSH credential (`ssh_credential_id`) or use a direct `ssh_key_path`. Password-based auth on nodes is restricted in production mode.

---

## SSH Credentials

All routes registered under `/api/ssh-credentials`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Required | List SSH credentials accessible to the current user |
| `POST` | `/` | Required | Upload and store an SSH private key |
| `DELETE` | `/<credential_id>` | Required | Delete an SSH credential |

Private key material is validated, normalized (to OpenSSH format), and fingerprinted on upload. The key is then AES-encrypted with `FIELD_ENCRYPT_KEY` before storage. Admins and managers can see all credentials; users see only their own.

**`POST /api/ssh-credentials` body:**

```json
{
  "name": "my-deploy-key",
  "private_key": "-----BEGIN OPENSSH PRIVATE KEY-----\n..."
}
```

---

## Webhooks

All routes registered under `/api/webhooks`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/generate/<jid>` | Required (`manage_webhooks`) | Generate a webhook secret for a job |
| `GET`, `POST` | `/trigger/<secret>` | **None** | Public trigger endpoint (secret is the auth mechanism) |
| `DELETE` | `/revoke/<jid>` | Required (`manage_webhooks`) | Revoke the webhook secret for a job |

### Webhook Trigger

`POST /api/webhooks/trigger/<secret>` (or `GET` for simple pings):

- No JWT or API key required — the URL secret itself is the authentication mechanism.
- The job must be enabled; disabled jobs return `403`.
- Payload validation: must be valid JSON object (if body is provided); max `32 KB`.

**Response `200`:**

```json
{
  "job_id": 1,
  "job_name": "backup-db",
  "status": "queued",
  "triggered_by": "webhook",
  "queue_id": 99
}
```

---

## Backup

All routes registered under `/api/backup`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/export` | Required | Export job definitions (JSON) |
| `POST` | `/import` | Required (`backup_restore`) | Import job definitions from a JSON backup |

**Export response `200`:**

```json
{
  "version": "1.0",
  "count": 42,
  "jobs": [ { "name": "...", "command": "...", "..." : "..." } ]
}
```

Admins and managers export all jobs; regular users export only their own.

**Import body:** the JSON object returned by the export endpoint. Imported jobs are assigned to the importing user's account.

> This is a job-definition backup only, not a full database backup. Use `pg_dump` / PostgreSQL backup tooling for disaster recovery.

---

## Analytics

All routes registered under `/api/analytics`. Requires `view_analytics` permission.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/summary` | Required | Dashboard summary: totals, success rate, recent failures |
| `GET` | `/runs_per_hour` | Required | Execution counts grouped by hour (last 24 h) |
| `GET` | `/runs_per_day` | Required | Execution counts grouped by day (last 30 days) |
| `GET` | `/job_stats` | Required | Per-job statistics: run count, success rate, average duration |
| `GET` | `/recent_failures` | Required | Most recent failed executions |
| `GET` | `/sparkline/<job_id>` | Required | Compact per-job execution history for sparkline charts |

Admins and managers see all-user analytics. Regular users see only their own jobs' data.

---

## Status

All routes registered under `/api/status`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/jobs` | Required | Return status summary for all visible jobs |
| `GET` | `/jobs/<jid>` | Required | Return status for one job |
| `GET` | `/badge/<jid>` | Required | Return an SVG status badge for one job |

The badge route returns `Content-Type: image/svg+xml` rather than JSON. Useful for embedding in README files.

---

## Audit Log

Route registered under `/api/audit`. Requires `view_audit_log` permission.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Required | Paginated audit log events |

**Audit event fields:** `action`, `target_type`, `target_id`, `target_name`, `actor_username`, `details` (JSON), `ip_address`, `user_agent`, `occurred_at`.

Common `action` values: `job.created`, `job.updated`, `job.deleted`, `job.toggled`, `job.run_requested`, `job.cancel_requested`, `job.bulk_enable`, `job.bulk_disable`, `job.bulk_delete`, `pipeline.created`, `webhook.generated`, `webhook.revoked`, `backup.imported`, `bulk_action.rate_limited`.

---

## AI

Route registered under `/api/ai`.

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/cron` | Required | Generate a cron expression from natural language |

Requires `ANTHROPIC_API_KEY` to be set. Returns `503` if unconfigured.

**Request body:**

```json
{ "text": "every weekday at 6am" }
```

**Response `200`:**

```json
{
  "cron": "0 6 * * 1-5",
  "explanation": "At 06:00, Monday through Friday"
}
```

**Error responses:** `400` (no input), `502` (AI API error), `503` (not configured), `504` (AI request timed out).

---

## Socket.IO

Socket.IO is served from the same Flask app origin (proxied via Nginx in Docker).

### Connection Authentication

The server validates credentials on `connect` and **rejects** clients with missing, invalid, revoked, or expired credentials.

Pass a credential using **one** of:

| Method | How |
| :--- | :--- |
| Query param | `?token=<jwt_access_token>` |
| `Authorization` header | `Authorization: Bearer <jwt_access_token>` |
| API key query param | `?api_key=cmk_...` |

After connecting, the `ws_authenticated` decorator re-validates credentials on every emitted event.

### Rooms

After successful authentication, the client is joined to rooms based on its role:

| Room | Who joins |
| :--- | :--- |
| `job:<job_id>` | Users who own the job (or all users if admin/manager) |
| `user:<user_id>` | The authenticated user's personal room |

### Events (server → client)

| Event | Payload | Description |
| :--- | :--- | :--- |
| `log` | `{job_id, queue_id, type, data}` | Live log line from a running execution |
| `job_status` | `{job_id, status, exit_code}` | Job status change (completed, failed, etc.) |

The `log` event payload `type` field is one of: `stdout`, `stderr`, `status`, `exit`.

---

## JavaScript Client Example

```js
import { io } from "socket.io-client";

const socket = io("http://localhost:5501", {
  query: { token: localStorage.getItem("access_token") }
});

socket.on("connect", () => console.log("Connected"));
socket.on("log", ({ job_id, type, data }) => {
  if (type === "stdout") console.log(`[job ${job_id}]`, data);
});
socket.on("disconnect", () => console.log("Disconnected"));
```

---

## cURL Quick Reference

```bash
# 1. Register (first user requires bootstrap_token)
curl -X POST http://localhost:5501/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!","bootstrap_token":"<token>"}'

# 2. Login and save token
TOKEN=$(curl -s -X POST http://localhost:5501/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!"}' | jq -r .token)

# 3. Create a shell job
curl -X POST http://localhost:5501/api/jobs/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"hello","command":"echo hi","cron_expr":"*/5 * * * *","job_type":"shell"}'

# 4. Run it immediately
curl -X POST http://localhost:5501/api/jobs/1/run \
  -H "Authorization: Bearer $TOKEN"

# 5. Check health
curl http://localhost:5501/api/health
```

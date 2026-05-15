# API Documentation

This document summarizes the Flask API routes implemented in `backend/routes/`
and `backend/app.py`.

The API is JSON-oriented unless otherwise noted. Authentication is handled by
JWT bearer tokens or API keys on routes decorated with `auth_required()`.

## Base URL

Local backend:

```text
http://localhost:5000
```

Frontend development uses the Vite proxy for `/api` and `/socket.io`.

## Authentication

Authenticated requests use:

```http
Authorization: Bearer <jwt_access_token>
```

API keys may be sent as:

```http
X-API-Key: <api_key>
```

or:

```http
Authorization: Bearer <cmk_api_key>
```

The frontend stores the access token in local storage and uses refresh-token
cookies for session refresh.

## Common Status Codes

| Status | Meaning |
| --- | --- |
| `200` | Request succeeded |
| `201` | Resource created |
| `400` | Invalid request body, query, or configuration |
| `401` | Missing or invalid authentication |
| `403` | Authenticated but not permitted |
| `404` | Resource not found |
| `409` | Conflict, such as duplicate username |
| `429` | Rate limit exceeded |
| `500` | Server error |
| `503` | Health check degraded |

## Health And Metrics

### `GET /api/health`

Returns service health, database status, uptime, scheduler state, queue counts,
runner task counts, active process heartbeats, and stale service names.

Auth: not required.

### `GET /api/metrics`

Returns job, execution, queue, runner, pipeline, and heartbeat counts.

Auth: required. User must have `view_analytics`.

## Auth And Account

Routes are registered under `/api/auth`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/register` | Register a user. The first user becomes `admin`; invite/bootstrap tokens can affect role. |
| `POST` | `/login` | Authenticate and return an access token plus session metadata. |
| `POST` | `/refresh` | Rotate refresh-token session and issue a new access token. |
| `POST` | `/logout` | Revoke the current refresh token and clear refresh cookie. |
| `GET` | `/me` | Return current user profile and permissions. |
| `GET` | `/me/notifications` | Return current user's notification settings. |
| `PUT` | `/me/notifications` | Update current user's notification settings. |
| `GET` | `/users` | List users. Admin permission required. |
| `PUT` | `/users/<uid>/role` | Update a user's role. Admin permission required. |
| `DELETE` | `/users/<uid>` | Delete a user. Admin permission required. |
| `GET` | `/permissions` | Return role/permission information. |
| `POST` | `/onboarding/complete` | Mark current user's onboarding complete. |
| `POST` | `/onboarding/reset/<uid>` | Reset a user's onboarding state. Admin permission required. |
| `GET` | `/invites` | List active invites. Admin permission required. |
| `POST` | `/invites` | Create an invite. Admin permission required. |
| `DELETE` | `/invites/<invite_id>` | Revoke an invite. Admin permission required. |
| `GET` | `/api-keys` | List current user's API keys. |
| `POST` | `/api-keys` | Create an API key. |
| `DELETE` | `/api-keys/<key_id>` | Revoke an API key. |
| `GET` | `/sessions` | List current user's refresh-token sessions. |
| `DELETE` | `/sessions/<session_id>` | Revoke a refresh-token session. |
| `POST` | `/password/change` | Change current user's password. |
| `POST` | `/password-reset/request` | Request a password reset token or notification. |
| `POST` | `/users/<uid>/password-reset` | Admin-issued password reset for a user. |
| `POST` | `/password-reset/confirm` | Confirm a password reset token and set a new password. |

Password policy is implemented in `backend/services/security.py`.

## Jobs

Routes are registered under `/api/jobs`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | List visible jobs. Optional tag filtering is supported by the frontend API wrapper. |
| `POST` | `/` | Create a job. |
| `PUT` | `/<jid>` | Update a job. |
| `DELETE` | `/<jid>` | Delete a job. |
| `POST` | `/<jid>/toggle` | Toggle enabled state. |
| `POST` | `/<jid>/run` | Enqueue or directly run a job depending on runtime mode. |
| `POST` | `/<jid>/cancel` | Request cancellation for a running or queued job. |
| `POST` | `/bulk` | Perform a bulk action on jobs. |
| `GET` | `/tags` | List known job tags. |
| `POST` | `/check-command` | Run command sanitizer checks and return warnings. |

Job types observed in services/tests:

- `shell`
- `http`
- `ssh`
- `port`

Sensitive job fields such as non-empty `env_vars` and SSH passwords depend on
`FIELD_ENCRYPT_KEY`.

## Executions

Routes are registered under `/api/executions`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Search/list executions. |
| `GET` | `/job/<job_id>` | List executions for a job. |
| `GET` | `/job/<job_id>/live` | List stored live log events for a job. |

Live logs are also delivered over Socket.IO.

## Pipelines

Routes are registered under `/api/pipelines`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | List pipelines. |
| `POST` | `/` | Create a pipeline. |
| `PUT` | `/<pid>` | Update a pipeline. |
| `DELETE` | `/<pid>` | Delete a pipeline. |
| `POST` | `/<pid>/run` | Enqueue a pipeline run. |
| `GET` | `/<pid>/runs` | List runs for a pipeline. |
| `POST` | `/runs/<run_id>/cancel` | Cancel a pipeline run. |

Pipeline steps are stored as JSON text in PostgreSQL.

## Nodes

Routes are registered under `/api/nodes`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | List nodes. |
| `POST` | `/` | Create a node. |
| `PUT` | `/<nid>` | Update a node. |
| `DELETE` | `/<nid>` | Delete a node. |
| `POST` | `/<nid>/test` | Test node connectivity. |

Password-based remote nodes are restricted by runtime mode and security checks.

## SSH Credentials

Routes are registered under `/api/ssh-credentials`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | List accessible SSH credentials. |
| `POST` | `/` | Create an SSH credential. |
| `DELETE` | `/<credential_id>` | Delete an SSH credential. |

Private key material is normalized and fingerprinted in
`backend/services/ssh_credentials.py`.

## Webhooks

Routes are registered under `/api/webhooks`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/generate/<jid>` | Generate a webhook secret for a job. |
| `GET`, `POST` | `/trigger/<secret>` | Public trigger endpoint for a webhook-backed job run. |
| `DELETE` | `/revoke/<jid>` | Revoke a job webhook secret. |

Webhook trigger payload validation lives in `backend/routes/webhooks.py`.

## Backup

Routes are registered under `/api/backup`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/export` | Export job definitions visible to the current user. |
| `POST` | `/import` | Import job definitions. Imported jobs are assigned to the importing user. |

This is not a full database backup. Use PostgreSQL backups for disaster recovery.

## Analytics

Routes are registered under `/api/analytics`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/summary` | Dashboard summary data. |
| `GET` | `/runs_per_hour` | Run counts grouped by hour. |
| `GET` | `/runs_per_day` | Run counts grouped by day. |
| `GET` | `/job_stats` | Per-job execution statistics. |
| `GET` | `/recent_failures` | Recent failed executions. |
| `GET` | `/sparkline/<job_id>` | Per-job sparkline data. |

Analytics routes require privileged analytics access.

## Status

Routes are registered under `/api/status`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/jobs` | Return status for visible jobs. |
| `GET` | `/jobs/<jid>` | Return status for one job. |
| `GET` | `/badge/<jid>` | Return an SVG badge for one job. |

The badge route returns SVG rather than JSON.

## Audit

Routes are registered under `/api/audit`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | List audit log events. |

Access is permission-controlled.

## AI

Routes are registered under `/api/ai`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/cron` | Generate or suggest a cron expression from text. |

This route depends on optional AI integration configuration through
`ANTHROPIC_API_KEY`.

## Socket.IO

Socket.IO is served from the Flask app and uses the same backend origin.

Connection authentication accepts:

- JWT access token in query parameter `token`
- JWT bearer token in `Authorization`
- API key in query parameter `api_key`

The server rejects missing, invalid, revoked, or expired credentials and joins
rooms based on the authenticated user's access.

# How CronManager runs a job

Docker Compose runs the React dashboard, Flask API, scheduler, worker, shell runner, and PostgreSQL 16. The database stores both job definitions and the queues that connect the processes.

```mermaid
flowchart LR
    Browser --> Nginx
    Nginx -->|API and Socket.IO| API
    API -->|Manual and webhook runs| Queue[(PostgreSQL execution_queue)]
    Scheduler -->|Due jobs| Queue
    Queue --> Worker
    Worker -->|HTTP, SSH, TCP| Target[Configured target]
    Worker -->|Shell jobs| Tasks[(PostgreSQL runner_tasks)]
    Tasks --> Runner
    Runner -->|Docker socket| Sandbox[Disposable container]
```

## Scheduling and execution

1. The scheduler obtains a PostgreSQL advisory lock and reconciles enabled jobs with APScheduler every 15 seconds by default. A cron trigger, manual run, or webhook adds an item to `execution_queue`.
2. The worker claims a pending item using `FOR UPDATE SKIP LOCKED`. For a job with a dependency, it checks the parent job's last status. An unsuccessful dependency fails the queued request. An atomic update to `jobs.is_running` prevents overlapping executions of the same job.
3. The worker executes HTTP, SSH, and TCP jobs directly. For shell jobs it writes a runner task, waits for the result, and saves it. Only the runner mounts the host Docker socket. Its containers have configurable CPU, memory, process, and temporary storage limits.
4. Execution history includes output, exit code, and timing. The dashboard listens for Socket.IO events and polls stored log events so it can follow jobs running in separate processes. A job can send email or Telegram notifications on failure or recovery.

A pipeline has one queue item for the whole run. The worker executes the saved steps in order and records the results in `pipeline_runs`. A failed step stops the pipeline by default. A step with `stop_on_fail` disabled lets the remaining steps run.

## Local development and health

`make backend-dev` uses an inline worker and runs shell jobs on the host. The API process handles manual requests. Run `make scheduler-dev` alongside it to trigger jobs on schedule.

In Compose, the API, worker, scheduler, and runner each write a process heartbeat. `GET /api/health` reports database connectivity, queue depth, age of the oldest pending item, and recent service heartbeats. The frontend and Nginx share one container. The optional Caddy overlay terminates HTTPS.

## Stored data

| Table | Purpose |
| :--- | :--- |
| `users` | Accounts with `role` (`admin`, `manager`, `user`), password hash, email, Telegram chat ID |
| `jobs` | Job definitions: type, command/URL, cron expression, retry config, SSH/HTTP fields, tags, env vars |
| `executions` | Historical execution records: stdout, stderr, exit code, timing, CPU/memory usage |
| `execution_queue` | Database-backed job queue — the coordination point between API/scheduler and workers |
| `runner_tasks` | Shell-specific sub-queue polled exclusively by the `runner` process |
| `execution_log_events` | Live log event stream (lines, status changes) per `queue_id` |
| `pipelines` | Named sequences of job steps stored as JSON |
| `pipeline_runs` | Pipeline execution instances with per-step results |
| `nodes` | Remote SSH target server definitions |
| `ssh_credentials` | Stored SSH private keys (encrypted at rest) with fingerprint tracking |
| `api_keys` | Long-lived `cmk_...` keys for programmatic/webhook access; support per-key permissions |
| `invites` | Time-limited invite tokens for controlled user registration with assigned roles |
| `refresh_tokens` | HTTP-only refresh token sessions for rotating JWT access tokens |
| `token_blocklist` | Revoked JWT JTIs checked during JWT authentication |
| `password_reset_tokens` | Secure one-time password reset tokens |
| `audit_logs` | Recorded account and job actions with actor and IP |
| `login_attempts` | Per-IP brute-force throttle window (5 attempts / 5 min → 15 min lockout) |
| `bulk_action_rate_limits` | Per-user bulk action throttle (20 requests / 60 s window) |
| `process_heartbeats` | Liveness records written every 5 s by each service (`api`, `worker`, `scheduler`, `runner`) |
| `circuit_breakers` | State machine for notification circuit breakers (`email`, `telegram`) |

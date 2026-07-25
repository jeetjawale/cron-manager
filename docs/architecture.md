# System Architecture

`cron-manager` is a self-hosted web application for defining, scheduling, running, observing, and backing up cron-style jobs.

The system is built as a zero-dependency container stack using Docker Compose, consisting of a React SPA frontend served by Nginx, a Flask control plane, PostgreSQL storage, and decoupled background worker, scheduler, and sandboxed shell runner processes.

---

## High-Level Architecture

```mermaid
flowchart TD
    subgraph Client["Client Tier"]
        Browser["User Web Browser"]
    end

    subgraph ContainerStack["Docker Compose Stack"]
        subgraph FrontendTier["Frontend Tier (Port 5500)"]
            Nginx["Nginx Reverse Proxy\n(React 19 SPA)"]
        end

        subgraph ControlTier["Control Plane Tier (Port 5501)"]
            API["Flask API Server\n(Gunicorn + Socket.IO)"]
        end

        subgraph ProcessingTier["Background Processing Tier"]
            Worker["Queue Worker\n(run_worker.py)"]
            Scheduler["Cron Scheduler\n(run_scheduler.py / APScheduler)"]
            Runner["Sandboxed Shell Runner\n(run_runner.py)"]
        end

        subgraph StorageTier["Data Tier (Port 5502)"]
            Postgres[("PostgreSQL 18\n(psycopg2 Connection Pool)")]
        end
    end

    subgraph HostSystem["Host System / Docker Daemon"]
        DockerSock["Docker Socket\n(/var/run/docker.sock)"]
        DockerSandbox["Isolated Docker Containers\n(busybox:1.36.1)"]
    end

    subgraph ExternalTargets["External Targets"]
        SSHNodes["Remote SSH Nodes"]
        WebServices["HTTP Webhooks / Endpoints"]
        NotifyTargets["Email (SMTP) / Telegram"]
    end

    %% Communications
    Browser -->|HTTP / WebSockets| Nginx
    Nginx -->|Proxy /api and /socket.io| API

    API -->|Read / Write / Auth| Postgres
    Worker -->|Poll execution_queue| Postgres
    Scheduler -->|Poll and Leader Lock| Postgres
    Runner -->|Poll runner_tasks| Postgres

    Scheduler -->|Enqueue Due Jobs| Postgres
    Worker -->|Enqueue Shell Tasks to runner_tasks| Postgres
    Worker -->|Execute HTTP and Port Jobs Directly| WebServices
    Worker -->|Execute SSH Jobs Directly| SSHNodes
    Worker -->|Send Failure / Recovery Alerts| NotifyTargets

    Runner -->|Spawn Sandbox| DockerSock
    DockerSock -->|Run Isolated Job| DockerSandbox

    API -.->|Real-time Logs over Socket.IO| Browser
```

---

## Job Execution Flow

### 1. Manual & Webhook Job Run

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Webhook
    participant API as Flask API
    participant DB as PostgreSQL (execution_queue)
    participant Worker as Worker Process
    participant RunnerDB as PostgreSQL (runner_tasks)
    participant Runner as Runner Process
    participant Docker as Docker Engine
    participant Sockets as Socket.IO Server

    User->>API: POST /api/jobs/{id}/run  (or webhook trigger)
    API->>API: Authenticate JWT / API Key; Check RBAC
    API->>DB: INSERT into execution_queue (status='pending')
    API-->>User: 202 Accepted {queue_id}

    Worker->>DB: SELECT ... FOR UPDATE SKIP LOCKED (claim pending item)

    alt Shell Job Type
        Worker->>RunnerDB: INSERT into runner_tasks (status='pending')
        Runner->>RunnerDB: Claim runner task (FOR UPDATE SKIP LOCKED)
        Runner->>Docker: docker run busybox:1.36.1 --cpus 1.0 --memory 256m ...
        Docker-->>Runner: Stream stdout/stderr + exit code
        Runner->>DB: INSERT into execution_log_events (live log lines)
        Runner->>Sockets: Emit 'log' event to job room
        Sockets-->>User: WebSocket live log stream
        Runner->>DB: UPDATE executions; UPDATE runner_tasks (status='done')
    else HTTP / SSH / Port Job Type
        Worker->>Worker: Execute HTTP request / SSH command / TCP probe directly
        Worker->>DB: INSERT into execution_log_events
        Worker->>Sockets: Emit 'log' event to job room
        Sockets-->>User: WebSocket live log stream
        Worker->>DB: UPDATE executions; UPDATE execution_queue (status='done')
    end

    Worker->>DB: UPDATE jobs SET last_status, is_running=0
    Worker-->>NotifyTargets: Send alert if notify_on_fail or notify_on_recover
```

### 2. Scheduled Cron Trigger

```mermaid
sequenceDiagram
    autonumber
    participant Scheduler as Scheduler Process
    participant DB as PostgreSQL
    participant Worker as Worker Process

    Scheduler->>DB: pg_advisory_lock() — Leader Election
    loop Every SCHEDULER_SYNC_SECONDS (default: 15s)
        Scheduler->>DB: Load all enabled jobs with cron_expr
        Scheduler->>Scheduler: Reconcile APScheduler in-memory jobs
    end
    Note over Scheduler: APScheduler fires when cron expression matches
    Scheduler->>DB: INSERT into execution_queue (triggered_by='scheduler')
    Worker->>DB: Claim and execute
```

### 3. Pipeline Run

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant API as Flask API
    participant DB as PostgreSQL
    participant Worker as Worker Process

    User->>API: POST /api/pipelines/{id}/run
    API->>DB: INSERT into pipeline_runs (status='running')
    API->>DB: INSERT into execution_queue (target_type='pipeline', pipeline_run_id=...)
    API-->>User: 202 Accepted {pipeline_run_id}

    Worker->>DB: Claim pipeline queue item
    loop For each step in pipeline.steps
        Worker->>DB: INSERT into execution_queue for step job
        Worker->>Worker: Execute step (shell/HTTP/SSH/port)
        Worker->>DB: Append step result to pipeline_runs.step_results
        Note over Worker: Abort remaining steps on failure
    end
    Worker->>DB: UPDATE pipeline_runs SET status, ended_at
```

---

## Data Model

### Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ jobs : "owns"
    users ||--o{ api_keys : "owns"
    users ||--o{ refresh_tokens : "has"
    users ||--o{ audit_logs : "performed by"
    users ||--o{ pipelines : "owns"
    users ||--o{ invites : "created by"
    users ||--o{ ssh_credentials : "owns"
    users ||--o{ nodes : "owns"

    jobs ||--o{ executions : "has history"
    jobs ||--o{ execution_queue : "enqueued via"
    jobs ||--o{ runner_tasks : "shell tasks"
    jobs ||--o{ execution_log_events : "emits logs"
    jobs }o--o| jobs : "depends_on"
    jobs }o--o| nodes : "targets"
    jobs }o--o| ssh_credentials : "authenticates via"

    execution_queue ||--o{ runner_tasks : "dispatches to runner"
    execution_queue ||--o{ execution_log_events : "associated logs"
    execution_queue }o--o| pipeline_runs : "belongs to"

    pipelines ||--o{ pipeline_runs : "has runs"
    pipeline_runs ||--o{ execution_queue : "queues steps"

    nodes }o--o| ssh_credentials : "uses"
```

### Core Tables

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
| `token_blocklist` | Revoked JWT JTIs — checked on every authenticated request and WebSocket event |
| `password_reset_tokens` | Secure one-time password reset tokens |
| `audit_logs` | Immutable audit trail of every create/update/delete/run action with actor and IP |
| `login_attempts` | Per-IP brute-force throttle window (5 attempts / 5 min → 15 min lockout) |
| `bulk_action_rate_limits` | Per-user bulk action throttle (20 requests / 60 s window) |
| `process_heartbeats` | Liveness records written every 5 s by each service (`api`, `worker`, `scheduler`, `runner`) |
| `circuit_breakers` | State machine for notification circuit breakers (`email`, `telegram`) |

### Key Schema Fields

**`jobs` table extras:**

| Field | Description |
| :--- | :--- |
| `job_type` | `shell`, `http`, `ssh`, `port` |
| `depends_on` | FK to another `jobs.id` — job waits for dependency to succeed |
| `env_vars` | JSON object — AES-encrypted at rest when `FIELD_ENCRYPT_KEY` is set |
| `is_running` | Distributed lock flag preventing concurrent duplicate execution |
| `last_status` | `unknown`, `success`, `failed` — updated after every execution |
| `webhook_secret` | Random URL-safe token — present means webhook-triggered runs are enabled |

**`execution_queue` statuses:** `pending` → `running` → `done` / `failed` / `cancelled`

**`runner_tasks` statuses:** `pending` → `running` → `done` / `failed` / `timed_out`

---

## Security Model & Trust Boundaries

```mermaid
flowchart LR
    subgraph PublicZone["Untrusted / External Zone"]
        Client["Browser / Webhook Client"]
    end

    subgraph AppZone["Application Trust Zone"]
        Frontend["Nginx (CORS + Proxy)"]
        APIControl["Flask API + Socket.IO"]
        WorkerProc["Worker Process"]
        SchedulerProc["Scheduler Process"]
        DB["PostgreSQL"]
    end

    subgraph HighTrustZone["High-Trust Sandbox Zone"]
        RunnerProc["Sandboxed Shell Runner"]
        Daemon["Docker Daemon Socket"]
        Container["Ephemeral Sandbox Container"]
    end

    Client -->|JWT / API Key| Frontend
    Frontend --> APIControl
    APIControl --> DB
    WorkerProc --> DB
    SchedulerProc --> DB
    WorkerProc -.->|runner_tasks queue| DB
    DB -.->|Poll tasks| RunnerProc
    RunnerProc =="/var/run/docker.sock"==> Daemon
    Daemon --> Container
```

### Security Principles

1. **Docker socket isolation** — `/var/run/docker.sock` is mounted **only** on the `runner` container. The `api`, `worker`, and `scheduler` containers have **no access** to the Docker daemon.

2. **Container sandboxing** — Shell commands run inside ephemeral Docker containers with:
   - CPU limit (`DOCKER_SANDBOX_CPUS`, default `1.0`)
   - Memory limit (`DOCKER_SANDBOX_MEMORY`, default `256m`)
   - PID limit (`DOCKER_SANDBOX_PIDS_LIMIT`, default `128`)
   - Temporary in-memory filesystem (`DOCKER_SANDBOX_TMPFS_SIZE`, default `64m`)
   - Containers are removed immediately after execution

3. **Field encryption** — SSH private keys, node passwords, and non-empty `env_vars` are AES-encrypted at rest using `FIELD_ENCRYPT_KEY`. Legacy plaintext rows are re-encrypted at startup when `NORMALIZE_LEGACY_SECRETS_ON_STARTUP=true`.

4. **WebSocket authentication** — The `on_connect` handler validates JWT or API key and rejects revoked tokens by querying the `token_blocklist`. Subsequent events use the `ws_authenticated` decorator for per-event re-validation.

5. **Rate limiting** — Login attempts are throttled per source IP (5 attempts per 5-minute window, 15-minute lockout). Bulk job actions are throttled per user (20 requests per 60-second window, max 1000 IDs per request).

6. **RBAC** — Every route checks role permissions. Regular users can only read and modify their own jobs; admins and managers have cross-user visibility.

7. **Concurrent execution guard** — The `is_running` column with a database-level index prevents duplicate concurrent execution of the same job.

8. **Notification circuit breakers** — Email and Telegram notifiers use circuit breakers (`circuit_breakers` table) to prevent alert storms when external services are down.

---

## Process Roles Breakdown

| Service | Container | Entrypoint | Docker Socket | Responsibilities |
| :--- | :--- | :--- | :--- | :--- |
| **Frontend** | `frontend` | Nginx | No | Serves React SPA; proxies `/api` and `/socket.io` |
| **API** | `api` | `python app.py` | No | REST endpoints, auth, RBAC, Socket.IO, audit logging |
| **Worker** | `worker` | `python scripts/run_worker.py` | No | Drains `execution_queue`; runs HTTP, SSH, port-check jobs; emits live logs |
| **Scheduler** | `scheduler` | `python scripts/run_scheduler.py` | No | Leader-elected APScheduler; reconciles cron jobs and enqueues due work |
| **Runner** | `runner` | `python scripts/run_runner.py` | **Yes** | Drains `runner_tasks`; spawns Docker sandbox containers for shell jobs |
| **PostgreSQL** | `postgres` | pg entrypoint | No | Persistent storage, queue coordination, advisory locks, LISTEN/NOTIFY |

### Worker Modes

| Mode | `WORKER_MODE` | Use Case |
| :--- | :--- | :--- |
| **External** (default) | `external` | Separate `worker` container — required in production |
| **Inline** | `inline` | Worker runs inside the API process — local dev only (`DEBUG=true` required) |

### Shell Runner Modes

| Mode | `SHELL_RUNNER` | Use Case |
| :--- | :--- | :--- |
| **Docker** (default) | `docker` | Sandboxed — required in production |
| **Local** | `local` | Runs commands directly on host — trusted local dev only (`DEBUG=true` required) |

---

## PostgreSQL LISTEN/NOTIFY

Migration `0010` installs a trigger on `execution_queue` that fires `pg_notify('execution_queue_new_item', ...)` on every insert. The worker process can `LISTEN` on this channel to wake up immediately instead of relying solely on its polling interval, reducing latency for manual job runs.

---

## Process Heartbeats

Every service writes a row to `process_heartbeats` every `PROCESS_HEARTBEAT_SECONDS` (default 5 s). The `/api/health` endpoint reports services as active when their latest heartbeat is within `PROCESS_STALE_SECONDS` (default 20 s). Services that miss this window appear in `stale_services` in the health response.

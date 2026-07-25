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
    end

    %% Communications
    Browser -->|HTTP / WebSockets| Nginx
    Nginx -->|Proxy /api & /socket.io| API
    
    API -->|Read / Write / Auth| Postgres
    Worker -->|Poll execution_queue| Postgres
    Scheduler -->|Poll & Leader Lock| Postgres
    Runner -->|Poll runner_tasks| Postgres
    
    Scheduler -->|Enqueue Due Jobs| Postgres
    Worker -->|Enqueue Shell Tasks| Postgres
    Worker -->|Execute HTTP & Port Jobs| WebServices
    Worker -->|Execute SSH Jobs| SSHNodes
    
    Runner -->|Spawn Sandbox| DockerSock
    DockerSock -->|Run Isolated Job| DockerSandbox
    
    API -.->|Real-time Logs over Socket.IO| Browser
```

---

## Job Execution Flow

### 1. Manual & Webhook Job Run Flow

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

    User->>API: POST /api/jobs/{id}/run
    API->>API: Authenticate JWT / API Key & Check RBAC
    API->>DB: Enqueue job into execution_queue
    API-->>User: 202 Accepted {execution_id}

    Worker->>DB: Claim next queued item
    
    alt Shell Job Type
        Worker->>RunnerDB: Enqueue shell task into runner_tasks
        Runner->>RunnerDB: Claim runner task
        Runner->>Docker: Run job in sandboxed container (busybox)
        Docker-->>Runner: Stream stdout/stderr & exit code
        Runner->>Sockets: Emit real-time log events
        Sockets-->>User: WebSocket live log stream
        Runner->>DB: Update execution status & log events
    else HTTP / SSH / Port Job Type
        Worker->>Worker: Execute HTTP/SSH/Port check directly
        Worker->>Sockets: Emit real-time log events
        Sockets-->>User: WebSocket live log stream
        Worker->>DB: Update execution status & log events
    end
```

### 2. Scheduled Cron Trigger Flow

```mermaid
sequenceDiagram
    autonumber
    participant Scheduler as Scheduler Process
    participant DB as PostgreSQL
    participant Worker as Worker Process

    Scheduler->>DB: Acquire PostgreSQL Advisory Lock (Leader Election)
    loop Every SCHEDULER_SYNC_SECONDS
        Scheduler->>DB: Reconcile & load enabled cron jobs
    end
    Note over Scheduler: APScheduler fires on cron expression
    Scheduler->>DB: Enqueue job into execution_queue
    Worker->>DB: Claim & execute job
```

---

## Data Model & Schema

```mermaid
erDiagram
    users ||--o{ jobs : "created by"
    users ||--o{ api_keys : "owns"
    users ||--o{ refresh_tokens : "has"
    users ||--o{ audit_logs : "performed by"
    
    jobs ||--o{ executions : "has history"
    jobs ||--o{ execution_queue : "enqueued in"
    jobs ||--o{ runner_tasks : "runs shell tasks"
    jobs ||--o{ execution_log_events : "emits logs"

    pipelines ||--o{ pipeline_runs : "has runs"
    nodes ||--o{ jobs : "targets"
    ssh_credentials ||--o{ jobs : "authenticates"

    users {
        int id PK
        string username
        string password_hash
        string role
        boolean is_active
        timestamp created_at
    }

    jobs {
        int id PK
        string name
        string job_type
        string command
        string cron_expr
        int enabled
        string tags
        string env_vars
        int timeout_seconds
        int retry_count
    }

    executions {
        int id PK
        int job_id FK
        timestamp started_at
        timestamp ended_at
        int exit_code
        string stdout
        string stderr
        string status
        string triggered_by
    }

    execution_queue {
        int id PK
        int job_id FK
        string status
        timestamp created_at
        timestamp locked_at
    }

    runner_tasks {
        int id PK
        int execution_id FK
        int job_id FK
        string command
        string status
    }
```

---

## Security Model & Trust Boundaries

```mermaid
flowchart LR
    subgraph PublicTrust["Untrusted / External Zone"]
        Client["Browser / Webhook Client"]
    end

    subgraph AppTrust["Application Trust Zone"]
        Frontend["Nginx Reverse Proxy"]
        APIControl["Flask API & Socket.IO"]
        DB["PostgreSQL Storage"]
        WorkerProc["Worker Process"]
        SchedulerProc["Scheduler Process"]
    end

    subgraph HighTrust["High-Trust Sandbox Zone"]
        RunnerProc["Sandboxed Shell Runner"]
        Daemon["Docker Daemon Socket"]
        Container["Container Sandbox"]
    end

    Client -->|JWT / API Key| Frontend
    Frontend --> APIControl
    APIControl --> DB
    WorkerProc --> DB
    SchedulerProc --> DB

    WorkerProc -.->|Shell Job Queue| DB
    DB -.->|Poll Task| RunnerProc
    
    RunnerProc == "/var/run/docker.sock" ==> Daemon
    Daemon --> Container
```

### Security Principles:
1. **Isolated Docker Socket**: The Docker socket (`/var/run/docker.sock`) is mounted **ONLY** on the `runner` container. The API, worker, scheduler, and frontend containers have **no access** to Docker daemon APIs.
2. **Container Sandboxing**: Shell commands run inside ephemeral Docker containers (`busybox:1.36.1`) with restricted CPU limits (`1.0`), memory limits (`256m`), PID limits (`128`), and temporary memory filesystems (`tmpfs`).
3. **Encrypted Storage**: Sensitive fields (SSH private keys, node passwords, environment variables) are encrypted at rest using AES field encryption (`FIELD_ENCRYPT_KEY`).
4. **WebSocket Security**: Socket.IO events validate JWT revocation (blocklist) and API key expiration before emitting live log streams.

---

## Process Roles Breakdown

| Service Role | Container | Responsibilities | Docker Socket Access |
| :--- | :--- | :--- | :--- |
| **Frontend** | `frontend` | Serves React SPA & proxies `/api` and `/socket.io` via Nginx. | No |
| **API** | `api` | Handles REST endpoints, authentication, RBAC, webhooks, audit logging, & WebSockets. | No |
| **PostgreSQL** | `postgres` | Persistent storage & database queue backplane. | No |
| **Worker** | `worker` | Drains `execution_queue`, executes HTTP/SSH/Port checks. | No |
| **Scheduler** | `scheduler` | Loads enabled jobs & enqueues due work using APScheduler. | No |
| **Runner** | `runner` | Drains `runner_tasks` & executes shell jobs in Docker sandboxes. | **Yes** |

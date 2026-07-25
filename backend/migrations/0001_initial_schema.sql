CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    role TEXT DEFAULT 'user',
    onboarded INTEGER DEFAULT 0,
    email TEXT DEFAULT '',
    telegram_chat_id TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS nodes (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    host TEXT NOT NULL,
    port INTEGER DEFAULT 22,
    username TEXT NOT NULL,
    password TEXT,
    ssh_key_path TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS jobs (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    command TEXT,
    job_type TEXT DEFAULT 'shell',
    node_id BIGINT REFERENCES nodes(id) ON DELETE SET NULL,
    http_url TEXT,
    http_method TEXT DEFAULT 'GET',
    http_headers TEXT DEFAULT '{}',
    http_body TEXT DEFAULT '',
    ssh_host TEXT,
    ssh_port INTEGER DEFAULT 22,
    ssh_user TEXT,
    ssh_password TEXT,
    ssh_key_path TEXT,
    cron_expr TEXT NOT NULL,
    enabled INTEGER DEFAULT 1,
    depends_on BIGINT REFERENCES jobs(id) ON DELETE SET NULL,
    retry_count INTEGER DEFAULT 0,
    retry_delay INTEGER DEFAULT 60,
    timeout_seconds INTEGER DEFAULT 0,
    webhook_secret TEXT,
    env_vars TEXT DEFAULT '{}',
    tags TEXT DEFAULT '[]',
    notify_on_fail INTEGER DEFAULT 0,
    notify_on_recover INTEGER DEFAULT 0,
    last_status TEXT DEFAULT 'unknown',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS executions (
    id BIGSERIAL PRIMARY KEY,
    job_id BIGINT REFERENCES jobs(id) ON DELETE CASCADE,
    started_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    exit_code INTEGER,
    stdout TEXT,
    stderr TEXT,
    cpu_used DOUBLE PRECISION,
    mem_used DOUBLE PRECISION,
    triggered_by TEXT DEFAULT 'scheduler'
);

CREATE TABLE IF NOT EXISTS pipelines (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    steps TEXT DEFAULT '[]',
    enabled INTEGER DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id BIGSERIAL PRIMARY KEY,
    pipeline_id BIGINT REFERENCES pipelines(id) ON DELETE CASCADE,
    started_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMPTZ,
    status TEXT DEFAULT 'running',
    step_results TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS alerts (
    id BIGSERIAL PRIMARY KEY,
    job_id BIGINT REFERENCES jobs(id) ON DELETE CASCADE,
    type TEXT,
    target TEXT,
    on_fail INTEGER DEFAULT 1,
    on_success INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS login_attempts (
    ip TEXT PRIMARY KEY,
    timestamps TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS token_blocklist (
    jti TEXT PRIMARY KEY,
    expires_at BIGINT
);

CREATE TABLE IF NOT EXISTS refresh_tokens (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at BIGINT NOT NULL,
    last_used_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    actor_user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    actor_username TEXT,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT,
    target_name TEXT,
    details TEXT DEFAULT '{}',
    ip_address TEXT,
    user_agent TEXT,
    occurred_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires_at ON refresh_tokens (expires_at);
CREATE INDEX IF NOT EXISTS idx_audit_logs_occurred_at ON audit_logs (occurred_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_user_id ON audit_logs (actor_user_id);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'users'
          AND column_name = 'created_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE users
        ALTER COLUMN created_at TYPE TIMESTAMPTZ
        USING created_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'nodes'
          AND column_name = 'created_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE nodes
        ALTER COLUMN created_at TYPE TIMESTAMPTZ
        USING created_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'jobs'
          AND column_name = 'created_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE jobs
        ALTER COLUMN created_at TYPE TIMESTAMPTZ
        USING created_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'executions'
          AND column_name = 'started_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE executions
        ALTER COLUMN started_at TYPE TIMESTAMPTZ
        USING started_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'executions'
          AND column_name = 'ended_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE executions
        ALTER COLUMN ended_at TYPE TIMESTAMPTZ
        USING ended_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'pipelines'
          AND column_name = 'created_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE pipelines
        ALTER COLUMN created_at TYPE TIMESTAMPTZ
        USING created_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'pipeline_runs'
          AND column_name = 'started_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE pipeline_runs
        ALTER COLUMN started_at TYPE TIMESTAMPTZ
        USING started_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'pipeline_runs'
          AND column_name = 'ended_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE pipeline_runs
        ALTER COLUMN ended_at TYPE TIMESTAMPTZ
        USING ended_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'refresh_tokens'
          AND column_name = 'last_used_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE refresh_tokens
        ALTER COLUMN last_used_at TYPE TIMESTAMPTZ
        USING last_used_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'refresh_tokens'
          AND column_name = 'revoked_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE refresh_tokens
        ALTER COLUMN revoked_at TYPE TIMESTAMPTZ
        USING revoked_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'refresh_tokens'
          AND column_name = 'created_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE refresh_tokens
        ALTER COLUMN created_at TYPE TIMESTAMPTZ
        USING created_at AT TIME ZONE 'UTC';
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'audit_logs'
          AND column_name = 'occurred_at' AND data_type <> 'timestamp with time zone'
    ) THEN
        ALTER TABLE audit_logs
        ALTER COLUMN occurred_at TYPE TIMESTAMPTZ
        USING occurred_at AT TIME ZONE 'UTC';
    END IF;
END $$;

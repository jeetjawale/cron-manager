CREATE TABLE IF NOT EXISTS runner_tasks (
    id BIGSERIAL PRIMARY KEY,
    job_id BIGINT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    queue_id BIGINT REFERENCES execution_queue(id) ON DELETE CASCADE,
    triggered_by TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    runner_id TEXT,
    result_payload TEXT,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_runner_tasks_status_created_at
ON runner_tasks (status, created_at);

CREATE INDEX IF NOT EXISTS idx_runner_tasks_job_id_status
ON runner_tasks (job_id, status);

CREATE TABLE IF NOT EXISTS process_heartbeats (
    process_type TEXT NOT NULL,
    process_id TEXT NOT NULL,
    hostname TEXT NOT NULL,
    pid INTEGER NOT NULL,
    details TEXT NOT NULL DEFAULT '{}',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (process_type, process_id)
);

CREATE INDEX IF NOT EXISTS idx_process_heartbeats_updated_at
ON process_heartbeats (updated_at);

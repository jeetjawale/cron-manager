-- BUG-002: Fix race condition in concurrent job execution prevention
-- Adds database-level coordination for preventing duplicate job execution

-- Add is_running flag to jobs table for distributed locking
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS is_running INTEGER DEFAULT 0;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS running_since TIMESTAMPTZ;

-- Add index for fast lookup of running jobs
CREATE INDEX IF NOT EXISTS idx_jobs_is_running ON jobs(is_running) WHERE is_running = 1;

-- Add running_instance_id to track which worker/process is running the job
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS running_instance_id TEXT;

-- Add function to clean up stale running jobs (to be called periodically)
-- Jobs that have been running for more than 1 hour are considered stale
UPDATE jobs
SET is_running = 0,
    running_since = NULL,
    running_instance_id = NULL
WHERE is_running = 1
  AND running_since < CURRENT_TIMESTAMP - INTERVAL '1 hour';

-- Add database indexes for performance (BUG-011)
CREATE INDEX IF NOT EXISTS idx_jobs_enabled ON jobs(enabled);
CREATE INDEX IF NOT EXISTS idx_jobs_last_status ON jobs(last_status);
CREATE INDEX IF NOT EXISTS idx_jobs_user_id_enabled ON jobs(user_id, enabled);

-- Add index on executions for job history lookups
CREATE INDEX IF NOT EXISTS idx_executions_job_id_started_at
ON executions(job_id, started_at DESC);

-- Add index on execution_queue for worker polling performance
CREATE INDEX IF NOT EXISTS idx_execution_queue_status_created
ON execution_queue(status, created_at)
WHERE status = 'pending';

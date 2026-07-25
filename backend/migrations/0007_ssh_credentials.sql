CREATE TABLE IF NOT EXISTS ssh_credentials (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    private_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ssh_credentials_user_id_created_at
ON ssh_credentials (user_id, created_at DESC);

ALTER TABLE nodes
ADD COLUMN IF NOT EXISTS ssh_credential_id BIGINT REFERENCES ssh_credentials(id) ON DELETE SET NULL;

ALTER TABLE jobs
ADD COLUMN IF NOT EXISTS ssh_credential_id BIGINT REFERENCES ssh_credentials(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_nodes_ssh_credential_id
ON nodes (ssh_credential_id);

CREATE INDEX IF NOT EXISTS idx_jobs_ssh_credential_id
ON jobs (ssh_credential_id);

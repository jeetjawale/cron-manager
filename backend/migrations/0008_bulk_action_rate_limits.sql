CREATE TABLE IF NOT EXISTS bulk_action_rate_limits (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    timestamps TEXT DEFAULT '[]'
);

CREATE INDEX IF NOT EXISTS idx_bulk_action_rate_limits_user_id
ON bulk_action_rate_limits (user_id);

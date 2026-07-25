CREATE TABLE IF NOT EXISTS refresh_rate_limits (
    ip TEXT PRIMARY KEY,
    timestamps TEXT DEFAULT '[]'
);

CREATE INDEX IF NOT EXISTS idx_refresh_rate_limits_ip
ON refresh_rate_limits (ip);

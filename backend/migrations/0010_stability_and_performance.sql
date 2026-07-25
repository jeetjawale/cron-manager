-- SEC-003 and Stability Improvements
CREATE TABLE IF NOT EXISTS circuit_breakers (
    service_name TEXT PRIMARY KEY,
    state TEXT NOT NULL DEFAULT 'closed', -- closed, open, half-open
    failure_count INTEGER NOT NULL DEFAULT 0,
    last_failure_at TIMESTAMPTZ,
    last_success_at TIMESTAMPTZ,
    opened_at TIMESTAMPTZ
);

-- Pre-populate for known services
INSERT INTO circuit_breakers (service_name) VALUES ('email') ON CONFLICT DO NOTHING;
INSERT INTO circuit_breakers (service_name) VALUES ('telegram') ON CONFLICT DO NOTHING;

-- For NOTIFY/LISTEN (Performance Rec 1)
CREATE OR REPLACE FUNCTION notify_execution_queue_insert()
RETURNS TRIGGER AS $$
BEGIN
    PERFORM pg_notify('execution_queue_new_item', NEW.id::text);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_notify_execution_queue_insert ON execution_queue;
CREATE TRIGGER trg_notify_execution_queue_insert
AFTER INSERT ON execution_queue
FOR EACH ROW
EXECUTE FUNCTION notify_execution_queue_insert();

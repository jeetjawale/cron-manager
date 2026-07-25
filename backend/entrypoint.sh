#!/bin/sh
set -e

# Run automatic database migrations if DATABASE_URL is set
if [ -n "$DATABASE_URL" ]; then
    echo "==> Running automatic database migrations..."
    python scripts/run_migrations.py || {
        echo "==> Migration warning: Migration failed or database already initialized."
    }
fi

echo "==> Starting application process: $@"
exec "$@"

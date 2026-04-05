# Contributing

Thanks for contributing to CronManager.

## Scope

CronManager is intended to be a self-hosted job scheduler for real operational use. Changes should prioritize:

- security over convenience
- predictable upgrades over one-off shortcuts
- clear operator documentation for anything production-facing
- tests for backend behavior changes

## Local Setup

1. Copy the environment file.

```bash
cp .env.example .env
```

2. Install dependencies.

```bash
make backend-install
make frontend-install
```

3. Start PostgreSQL and run migrations.

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make db-migrate
```

4. Start the app.

```bash
make backend-dev
make frontend-dev
```

## Validation

Run the checks relevant to your change before opening a PR.

```bash
make test-py-testdb
cd frontend && npm run lint && npm run build
```

Notes:

- `backend/tests` resets the target database schema before each run.
- `make test-py-devdb` is destructive and should not be used casually.
- Frontend changes should build cleanly even when they are mostly styling work.

## Pull Requests

Keep PRs focused and include:

- the problem being solved
- any security or operational tradeoffs
- screenshots for UI changes
- migration notes if schema or runtime behavior changes

If you modify job execution, auth, backup/restore, or secret handling, include tests or explain the gap explicitly.

## Design Constraints

- Production should use `WORKER_MODE=external`.
- Production should use `SHELL_RUNNER=docker`.
- Features that expand execution power need an explicit threat-model explanation.
- Backward compatibility for backup/import and database migrations matters.

## Release Readiness

Before tagging a release, verify:

- backend CI passes
- frontend lint/build passes
- migrations apply cleanly on a fresh database
- README and environment docs match the current runtime model
- any new env vars are documented in `.env.example`

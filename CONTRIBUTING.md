# Contributing

Thank you for contributing to `cron-manager`.

This project is a self-hosted job scheduler and execution system. Contributions should treat the API, worker, scheduler, runner, database, and Docker-backed execution path as operational infrastructure, not as a toy demo.

## Prerequisites

Install the tools used by the repository:

- Python 3.10 or newer. CI and Docker use Python 3.11.
- Node.js 20 and npm.
- PostgreSQL 14 or newer. Docker Compose uses PostgreSQL 16.
- Docker and Docker Compose if you work on Compose, deployment, or Docker-backed shell execution.
- `psql` if you use `make db-reset`.

## Development Environment Setup

Clone the repository:

```bash
git clone https://github.com/jeetjawale/cron-manager.git
cd cron-manager
```

Create local environment configuration:

```bash
cp .env.example .env
```

Install backend and frontend dependencies:

```bash
make backend-install
make frontend-install
```

Configure PostgreSQL and run migrations:

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make db-migrate
```

Start the backend API:

```bash
make backend-dev
```

Start the frontend in another terminal:

```bash
make frontend-dev
```

Open:

```text
http://localhost:5173
```

Run a dedicated local scheduler when testing scheduled cron behavior:

```bash
make scheduler-dev
```

## Dependency Installation

Backend dependencies are defined in:

- `backend/requirements.txt`
- `backend/requirements-dev.txt`

Install them through the repository Make target:

```bash
make backend-install
```

Frontend dependencies are defined in:

- `frontend/package.json`
- `frontend/package-lock.json`

Install them through:

```bash
make frontend-install
```

In CI-like frontend environments, use:

```bash
cd frontend
npm ci
```

## Running Tests And Linting

Run Python linting:

```bash
make lint-py
```

Run Python format check:

```bash
make fmt-py-check
```

Run backend tests against the default dedicated local test database:

```bash
make test-py-testdb
```

Or provide an explicit test database:

```bash
export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
make test-py
```

The backend pytest suite resets the target database schema. Do not point `TEST_DATABASE_URL` at a database you need to keep.

Run the Bash API compatibility suite against a running backend:

```bash
make test-bash
```

Run production-shape checks:

```bash
export DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager
make test-prod-smoke

export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
make test-prod-integration
```

Run frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

Run browser E2E tests:

```bash
export TEST_DATABASE_URL=postgresql://cronmanager:example-password@localhost:5432/cronmanager_test
cd frontend
npm run test:e2e
```

## Branch Naming

Use short, descriptive branch names:

- `feature/pipeline-run-cancel`
- `fix/refresh-token-rotation`
- `chore/update-ci-python`
- `docs/security-model-runner`
- `test/websocket-revocation`

Prefer one focused change per branch.

## Commit Messages

Use Conventional Commits.

Examples relevant to this repository:

```text
feat(jobs): add bulk pause action
fix(auth): revoke refresh session after password change
fix(runner): preserve timeout result for docker tasks
test(api): cover webhook ownership checks
docs(deploy): clarify runner docker socket boundary
chore(frontend): update vite config comments
refactor(backup): simplify import validation flow
```

Common types:

- `feat`: user-visible feature.
- `fix`: bug fix.
- `docs`: documentation only.
- `test`: tests only.
- `chore`: maintenance, CI, dependency, or repo hygiene.
- `refactor`: behavior-preserving code change.
- `security`: security hardening or vulnerability fix.

Use a breaking-change footer when behavior or configuration compatibility changes:

```text
BREAKING CHANGE: DEBUG=false now rejects local shell execution.
```

## Pull Request Workflow

1. Open an issue first for large behavior changes, runtime changes, migrations, auth changes, or shell execution changes.
2. Keep the PR focused on one problem.
3. Update tests for backend behavior changes.
4. Update frontend tests or screenshots for user-facing UI changes.
5. Update `.env.example`, `README.md`, or `docs/DEPLOYMENT.md` when configuration or deployment behavior changes.
6. Run the relevant validation commands locally.
7. Describe security, migration, and operational impact in the PR.

## Code Review Checklist

Reviewers should check:

- The change matches the stated problem and does not add unrelated refactors.
- New or changed environment variables are documented.
- Database migrations are idempotent and safe on existing PostgreSQL data.
- Auth, API key, session, permission, and ownership checks are preserved.
- Shell, SSH, webhook, backup, and credential flows include tests when behavior changes.
- Production guards still reject unsafe runtime combinations.
- API, worker, scheduler, and runner responsibilities remain separated.
- Frontend API calls match backend routes.
- UI changes build cleanly and do not break auth/onboarding flows.
- Docker socket access remains isolated to the runner service in Compose.

## Coding Standards

Backend:

- Match the existing Flask blueprint and service-module structure.
- Use `models.database.get_connection()` or the existing connection helpers.
- Keep migrations in `backend/migrations/` as SQL files.
- Use PostgreSQL-compatible SQL. SQLite is not supported.
- Keep runtime configuration in `backend/config.py`.
- Keep security-sensitive validation near the relevant service or route.
- Run Ruff before opening a PR.

Frontend:

- Match the existing React/Vite structure under `frontend/src`.
- Use the existing `frontend/src/api.js` API wrapper for backend calls.
- Keep auth/session behavior coordinated with `frontend/src/context`.
- Run ESLint and build before opening a PR.
- Add or update Playwright tests for auth/session or high-risk UI flows.

Security-sensitive areas:

- Treat shell execution, SSH credentials, job environment variables, API keys, password reset, refresh tokens, and Docker access as high risk.
- Do not log secrets, tokens, private keys, passwords, or decrypted environment variables.
- Preserve field encryption behavior for sensitive stored data.
- Do not relax runtime guards without a clear threat-model explanation and tests.

## Documentation Guidelines

Update documentation when you change:

- Environment variables.
- Deployment process or runtime roles.
- Docker Compose behavior.
- Migrations or backup/restore semantics.
- API routes or authentication behavior.
- Security boundaries or shell execution behavior.

Documentation should use commands that exist in this repository. Do not describe unsupported workflows such as Kubernetes, release publishing, coverage reporting, or OpenAPI generation unless the supporting files are added.

## Reporting Bugs

Use a bug report when something currently implemented behaves incorrectly.

Include:

- What command, page, or API route failed.
- Steps to reproduce.
- Expected and actual behavior.
- Backend/frontend versions or commit SHA.
- OS and browser if UI-related.
- Python, Node, PostgreSQL, and Docker versions when relevant.
- Redacted logs or request/response details.

Do not put secrets, JWTs, API keys, private keys, passwords, or real webhook secrets in public issues.

## Requesting Features

Use a feature request when proposing new behavior.

Include:

- Problem statement.
- Proposed behavior.
- Who needs it: operator, admin, manager, user, or deployment maintainer.
- Security and operational impact.
- Alternatives considered.

Features that increase execution power, credential handling, or network access need explicit security reasoning before implementation.

## Security Reports

Do not report vulnerabilities through public issues. Follow [SECURITY.md](SECURITY.md).

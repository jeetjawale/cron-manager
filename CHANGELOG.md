# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project intends to follow [Semantic Versioning](https://semver.org/)
once tagged releases are published.

## [Unreleased]

### Added

### Changed

### Deprecated

### Removed

### Fixed

### Security

## [0.1.0] - 2026-05-15

### Added

- Flask API with route blueprints for auth, jobs, executions, pipelines, nodes,
  SSH credentials, webhooks, backup, analytics, status, audit, and AI cron
  generation.
- React/Vite frontend with dashboard, jobs, pipelines, nodes, timeline, logs,
  backup, audit, users, account, onboarding, and login pages.
- PostgreSQL schema migrations and a psycopg2 connection-pool database layer.
- Queue-backed job execution with API, worker, runner, and scheduler process
  roles.
- Shell, HTTP, SSH, and port-check job execution paths.
- Live execution log events over Socket.IO.
- Role-based access control for `admin`, `manager`, and `user`.
- Refresh-token sessions, token blocklist, API keys, invites, and password reset
  flows.
- Pipeline run creation, history, and cancellation.
- Webhook generation, triggering, and revocation for jobs.
- Job export/import backup endpoints.
- Dashboard analytics, job status endpoints, and SVG status badges.
- SMTP and Telegram notification integrations.
- Optional Anthropic-backed cron expression generation through
  `ANTHROPIC_API_KEY`.
- Docker Compose stack for PostgreSQL, API, worker, scheduler, runner, and
  frontend services.
- Backend pytest suite, Bash API compatibility suite, production smoke check,
  production integration check, and frontend Playwright E2E tests.
- GitHub Actions workflow for backend Ruff/pytest/smoke checks and frontend
  lint/build checks.

### Changed

- Documented the supported production runtime split in `docs/DEPLOYMENT.md`.
- Documented the runner and Docker socket trust boundary in
  `docs/SECURITY_MODEL.md`.

### Deprecated

### Removed

### Fixed

- Added production runtime guards for unsafe process-role and shell-runner
  combinations.
- Added WebSocket authentication checks for revoked JWTs and revoked or expired
  API keys.

### Security

- Added field encryption support for sensitive stored values through
  `FIELD_ENCRYPT_KEY`.
- Added command sanitization for high-risk shell patterns.
- Isolated Docker socket access to the runner service in `docker-compose.yml`.
- Added Docker-backed shell sandbox configuration with capability, network,
  filesystem, CPU, memory, PID, and tmpfs limits.
- Added audit logging, token revocation, password policy checks, and rate-limit
  tables for auth and bulk actions.

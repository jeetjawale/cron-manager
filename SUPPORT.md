# Support

This document explains where to get help with `cron-manager` and what
information to include.

## Before Asking For Help

Check these documents first:

- [README.md](README.md) for setup, usage, testing, and configuration.
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for production process layout,
  Docker Compose, backups, restore, and upgrades.
- [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md) for shell execution and
  runner trust boundaries.
- [docs/architecture.md](docs/architecture.md) for system layout and runtime
  components.
- [docs/api.md](docs/api.md) for route-level API documentation.

## Bugs

Use the GitHub bug report template:

```text
https://github.com/jeetjawale/cron-manager/issues/new?template=bug_report.md
```

Include:

- affected page, API route, process, or deployment step
- reproduction steps
- expected and actual behavior
- commit SHA or branch
- redacted logs from API, worker, scheduler, runner, browser console, or Docker
  Compose
- relevant non-secret settings such as `DEBUG`, `WORKER_MODE`,
  `RUN_SCHEDULER`, `SHELL_RUNNER`, `FRONTEND_URL`, and `VITE_API_URL`

Do not include real secrets, JWTs, API keys, passwords, private keys, webhook
secrets, `JWT_SECRET_KEY`, `FIELD_ENCRYPT_KEY`, SMTP credentials, Telegram
tokens, or Anthropic API keys.

## Feature Requests

Use the GitHub feature request template:

```text
https://github.com/jeetjawale/cron-manager/issues/new?template=feature_request.md
```

Feature requests should describe:

- the problem
- the proposed behavior
- the affected users or operators
- security and deployment impact
- alternatives considered

Features that affect shell execution, SSH credentials, webhooks, encrypted
fields, API keys, sessions, backup/import, or Docker runner access need explicit
security reasoning.

## Security Issues

Do not open public issues for vulnerabilities.

Follow [SECURITY.md](SECURITY.md). Use GitHub private vulnerability reporting
when available:

```text
https://github.com/jeetjawale/cron-manager/security/advisories/new
```

## Deployment Help

Deployment support is best-effort and should include:

- deployment mode: local, Docker Compose, systemd/Nginx, or other
- PostgreSQL version
- Python and Node versions
- whether API, worker, scheduler, and runner are separate processes
- whether the runner has Docker socket access
- reverse proxy and HTTPS configuration, with secrets redacted

The supported production shape is documented in
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Maintainer Contact

Primary maintainer:

```text
https://github.com/jeetjawale
```

Use repository issues for ordinary support. Use the private security process for
security-sensitive reports.

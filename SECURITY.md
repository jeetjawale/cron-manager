# Security Policy

`cron-manager` is a self-hosted operational tool that can run shell, HTTP, SSH,
port-check, webhook, and pipeline workloads. Treat every production deployment as
privileged infrastructure.

Read the project security model before exposing an instance outside a trusted
network:

- [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)

## Supported Versions

The repository currently exposes version `0.1.0` in `frontend/package.json` and
does not yet publish tagged release lines.

| Version | Supported |
| --- | --- |
| `main` branch | Yes, best effort |
| `0.1.x` | Yes, once tagged releases are published |
| Older untagged snapshots | No |

Until tagged releases exist, security fixes are expected to land on `main`.

## Reporting a Vulnerability

Do not open a public GitHub issue for security-sensitive reports.

Use GitHub's private vulnerability reporting flow when available:

```text
https://github.com/jeetjawale/cron-manager/security/advisories/new
```

If that path is unavailable, contact the repository maintainer through the
GitHub owner profile and request a private reporting channel:

```text
https://github.com/jeetjawale
```

Include:

- affected version, branch, tag, or commit SHA
- deployment mode: local, Docker Compose, systemd/Nginx, or other
- relevant configuration, with secrets redacted
- clear reproduction steps
- expected and actual impact
- whether shell jobs, SSH credentials, webhooks, API keys, password reset, or
  Docker runner access are involved

Do not include real JWTs, API keys, refresh tokens, private keys, passwords,
webhook secrets, `FIELD_ENCRYPT_KEY`, `JWT_SECRET_KEY`, SMTP credentials,
Telegram tokens, or Anthropic API keys in the report.

## Response Timeline

The maintainer will use the following best-effort SLA:

| Step | Target |
| --- | --- |
| Acknowledge report | Within 3 business days |
| Initial triage | Within 7 business days |
| Severity and impact assessment | Within 10 business days |
| Fix plan or mitigation guidance | Within 14 business days for confirmed issues |
| Patch release or public advisory | Based on severity and coordinated disclosure plan |

Critical issues that enable unauthorized command execution, credential
disclosure, authentication bypass, or runner/Docker host compromise will be
prioritized over lower-risk reports.

## Coordinated Disclosure

Please give the maintainer time to investigate and patch before public
disclosure.

Expected process:

1. Reporter submits a private report.
2. Maintainer acknowledges receipt and may request reproduction details.
3. Maintainer validates impact and determines severity.
4. Maintainer prepares a fix, mitigation, or documentation update.
5. Reporter and maintainer coordinate advisory publication timing.
6. Public disclosure happens after a patch or mitigation is available, unless
   active exploitation requires faster public guidance.

If the vulnerability is already being actively exploited, say so clearly in the
private report.

## Security Boundaries

Current implemented boundaries include:

- JWT access tokens with refresh-token sessions.
- Token blocklist and refresh-token revocation.
- API keys stored as hashes.
- Role-based access control for `admin`, `manager`, and `user`.
- Login, refresh, and bulk-action rate limit tables.
- Password strength validation.
- Password reset token flow.
- CORS and Socket.IO origins restricted by `FRONTEND_URL`.
- Secure-cookie support through `COOKIE_SECURE`.
- Runtime guards in `backend/config.py`.
- Field encryption for sensitive stored values through `FIELD_ENCRYPT_KEY`.
- SSH credential handling.
- Command sanitizer for high-risk shell patterns.
- Docker-backed shell execution with resource limits and restricted job
  containers.
- Docker socket mounted only on the `runner` service in `docker-compose.yml`.
- WebSocket authentication and token/API-key revocation checks.
- Audit logging.

## Deployment Requirements

Production operators should verify:

- `DEBUG=false`
- `WORKER_MODE=external`
- `SHELL_RUNNER=docker`
- `RUN_SCHEDULER=false` on the API process
- `RUN_SCHEDULER=true` only on a dedicated scheduler process
- `COOKIE_SECURE=true` behind HTTPS
- strong unique `JWT_SECRET_KEY`
- configured `FIELD_ENCRYPT_KEY`
- PostgreSQL backups include the data needed to retain encrypted values
- API, worker, scheduler, and runner are separate managed roles
- Docker socket access is limited to the runner

Docker-backed execution reduces the exposure of individual shell jobs, but Docker
daemon access remains a high-trust host boundary.

## Known Design Limits

These are current design limits, not hidden vulnerabilities:

- Docker-socket-backed execution is powerful and should be isolated carefully.
- `SHELL_RUNNER=local` is intended for development and is rejected by runtime
  guards when `DEBUG=false`.
- Field encryption depends on a correctly configured `FIELD_ENCRYPT_KEY`.
- The frontend stores the access token in browser local storage.
- Production deployment safety depends on operator configuration, reverse proxy
  TLS, and process separation.
- Coverage reporting is not configured.
- Playwright E2E tests run in GitHub Actions, but coverage remains focused on
  selected browser auth/session and app flows rather than exhaustive UI
  coverage.

## Contributor Security Practices

When contributing code:

- Do not log secrets, tokens, private keys, passwords, decrypted job
  environment variables, webhook secrets, SMTP credentials, Telegram tokens, or
  AI provider keys.
- Keep `FIELD_ENCRYPT_KEY` handling centralized through the existing encryption
  helpers.
- Do not weaken `validate_runtime()` guards without tests and a security
  rationale.
- Preserve ownership and permission checks on jobs, pipelines, nodes, SSH
  credentials, webhooks, backups, audit logs, and user management routes.
- Treat shell execution, SSH execution, Docker access, webhooks, backup/import,
  password reset, sessions, refresh tokens, and API keys as high-risk paths.
- Add or update backend tests for auth, permission, queue, runner, webhook, and
  secret-handling changes.
- Add or update Playwright tests for browser session/auth changes.
- Keep Docker socket access isolated to the runner service in Compose.
- Update `.env.example`, `README.md`, and deployment docs when adding or changing
  security-relevant environment variables.

## Out Of Scope

The following are generally out of scope unless they demonstrate a concrete
security impact in `cron-manager`:

- Reports against unsupported, modified, or intentionally insecure deployments.
- Issues caused by publishing real secrets in screenshots, logs, or public
  issues.
- Denial-of-service reports that only affect a local development instance.
- Findings that require `DEBUG=true` and local shell execution in a trusted
  development environment.

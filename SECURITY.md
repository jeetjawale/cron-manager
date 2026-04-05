# Security Policy

## Supported Use

CronManager is a self-hosted operational tool. It can execute shell, HTTP, SSH, and pipeline workloads. Treat it as privileged infrastructure.

## Reporting a Vulnerability

Do not open a public GitHub issue for security-sensitive reports.

Send a private report to the project maintainer with:

- affected version or commit
- impact
- reproduction steps
- any required configuration details

If no dedicated security contact is configured yet, use a private maintainer contact path before public disclosure.

## Deployment Warnings

The default containerized execution model may require access to the Docker socket. That is a high-trust deployment choice and should be treated as host-level risk.

See [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md) for the current execution trust model, unsafe fallback rules, and recommended production posture.
See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for restore, upgrade, reverse proxy, and secret-handling guidance.

Operators should also ensure:

- `DEBUG=false` in production
- `JWT_SECRET_KEY` is unique and at least 32 characters
- `FIELD_ENCRYPT_KEY` is configured before storing sensitive job data
- HTTPS is used before enabling browser access from untrusted networks
- `COOKIE_SECURE=true` when not on localhost

## Current Security Boundaries

- API auth uses JWT access tokens and refresh-token sessions
- API keys are hashed before storage
- runtime guards reject several unsafe production configurations
- field encryption exists for sensitive stored values when `FIELD_ENCRYPT_KEY` is configured

## Known Gaps

These are not hidden vulnerabilities; they are current design limits that operators should understand:

- Docker-socket-backed execution is powerful and should be isolated carefully
- local shell execution and debug fallback are intentionally limited and should never be treated as production-safe isolation
- field encryption is configuration-dependent rather than universally enforced
- the CI suite covers backend behavior more thoroughly than production deployment topology

## Disclosure Expectations

Please give the maintainer a reasonable window to investigate and patch issues before public disclosure.

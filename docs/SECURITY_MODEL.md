# Security Model

CronManager is a privileged automation system. It stores credentials, schedules execution, and can run shell or SSH workloads that affect other systems. Treat the API, worker, scheduler, database, and any execution backend as part of the same trust boundary unless you deliberately separate them.

## Primary Trust Boundaries

- Browser and API: normal authenticated application boundary.
- API, worker, scheduler, and PostgreSQL: privileged internal control plane.
- Shell execution backend: highest-risk boundary because it can run arbitrary operator-supplied commands.

## Shell Execution Modes

### `SHELL_RUNNER=docker`

This is the only production-accepted mode today.

What it does:

- Launches shell jobs in a short-lived Docker container.
- Drops Linux capabilities and uses `no-new-privileges`.
- Disables networking with `--network none`.
- Applies CPU, memory, PID, read-only filesystem, and tmpfs limits.

What it does not do:

- It does not make Docker daemon access low risk.
- It does not protect the host if the surrounding deployment gives the app broad Docker control.
- It does not turn multi-tenant arbitrary shell execution into a safe default.

Operational implication:

- If the API, worker, or scheduler can talk to the Docker daemon, especially through `/var/run/docker.sock`, those processes should be treated as high trust and close to host-level privilege.

### `SHELL_RUNNER=local`

This mode runs shell jobs directly on the host with `/bin/sh -lc`.

- It is acceptable only for local development or tightly controlled debugging.
- It is rejected automatically when `DEBUG=false`.
- It should never be presented as a production isolation boundary.

### Unsafe Fallback

`ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK=true` permits a debug-only downgrade from Docker execution to direct host execution if Docker is unavailable.

- This is intentionally disabled by default.
- It requires `UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED=true`.
- It is rejected when `DEBUG=false`.

Use it only when you are explicitly debugging local development behavior and you understand that shell jobs may run directly on the host.

## Recommended Production Posture

- Run with `DEBUG=false`.
- Keep `WORKER_MODE=external`.
- Use `SHELL_RUNNER=docker`.
- Set strong unique `JWT_SECRET_KEY` and `FIELD_ENCRYPT_KEY` values.
- Put the app behind HTTPS and set `COOKIE_SECURE=true`.
- Mount `/var/run/docker.sock` ONLY on the runner service.
- Do NOT mount Docker socket on API, worker, or scheduler containers.
- Prefer deploying the runner on a separate host from the API for defense in depth.
- Assume anyone who can submit shell jobs is requesting privileged automation.

## Current Design Limits

- Docker-backed execution still relies on a high-trust daemon boundary.
- The production smoke check validates startup/runtime shape, not full end-to-end execution under hardened topology.
- The runner service is the only process that requires Docker socket access.

Operational deployment guidance lives in [docs/DEPLOYMENT.md](DEPLOYMENT.md).

## Next Hardening Steps

- Move shell execution into a separate runner service with a narrower API.
- Add production-path tests that validate worker, scheduler, and shell execution together.
- Expand and keep the deployment guide current as the production posture changes.

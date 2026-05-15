---
name: Bug report
about: Report incorrect behavior in the cron-manager API, frontend, worker, scheduler, runner, or deployment setup
title: "[Bug]: "
labels: bug
assignees: ""
---

## Describe the bug

Describe what is failing and which part of `cron-manager` is affected:

- Frontend page or flow:
- Backend API route:
- Worker, scheduler, or runner process:
- Docker Compose or deployment:
- Database migration or PostgreSQL behavior:

## Steps to reproduce

1. 
2. 
3. 

Include the command, API request, UI action, job definition, pipeline, webhook, or deployment step that triggers the problem.

## Expected behavior

What should happen?

## Actual behavior

What happened instead?

If there is an error response, paste the redacted response body and status code.

## Screenshots

If this is a frontend issue, add screenshots or a short screen recording.

## Environment

- OS:
- Browser and version, if frontend-related:
- Python version:
- Node.js version:
- npm version:
- PostgreSQL version:
- Docker version, if relevant:
- Docker Compose version, if relevant:
- `cron-manager` commit SHA or branch:
- Deployment mode:
  - [ ] Local development with `make backend-dev` / `make frontend-dev`
  - [ ] Docker Compose
  - [ ] systemd/Nginx via `deploy.sh`
  - [ ] Other

## Configuration

List relevant non-secret settings:

- `DEBUG`:
- `WORKER_MODE`:
- `RUN_SCHEDULER`:
- `SHELL_RUNNER`:
- `COOKIE_SECURE`:
- `FRONTEND_URL`:
- `VITE_API_URL`:

Do not paste real secrets, JWTs, API keys, refresh tokens, private keys, passwords, webhook secrets, `JWT_SECRET_KEY`, `FIELD_ENCRYPT_KEY`, SMTP credentials, Telegram tokens, or Anthropic API keys.

## Logs

Paste relevant redacted logs from:

- Flask API process
- Worker process
- Scheduler process
- Runner process
- Browser console
- Docker Compose logs
- PostgreSQL logs

## Additional context

Add any extra context, including whether the issue affects shell execution, SSH credentials, webhooks, backups, auth/session behavior, migrations, or live logs.

## Description

Describe the change and why it is needed.

## Related issues

Closes #

## Type of change

- [ ] Bug fix
- [ ] Feature
- [ ] Breaking change
- [ ] Documentation
- [ ] Tests
- [ ] Refactor
- [ ] Security hardening
- [ ] CI/build/dependency maintenance

## Areas affected

- [ ] Backend API
- [ ] Frontend
- [ ] Database migrations
- [ ] Worker, scheduler, runner, or queue
- [ ] Shell, HTTP, SSH, or port execution
- [ ] Auth, users, sessions, invites, or API keys
- [ ] Webhooks
- [ ] Backup/import/export
- [ ] Analytics, status, audit, or live logs
- [ ] Docker Compose or deployment
- [ ] Documentation

## Testing done

- [ ] `make lint-py`
- [ ] `make fmt-py-check`
- [ ] `make test-py`
- [ ] `make test-py-testdb`
- [ ] `make test-bash`
- [ ] `make test-prod-smoke`
- [ ] `make test-prod-integration`
- [ ] `cd frontend && npm run lint`
- [ ] `cd frontend && npm run build`
- [ ] `cd frontend && npm run test:e2e`
- [ ] Manual browser testing
- [ ] Not run; explain why:

## Code review checklist

- [ ] The change is focused and does not include unrelated refactors.
- [ ] New or changed environment variables are documented in `.env.example` and README.
- [ ] Database changes include idempotent PostgreSQL migrations.
- [ ] Auth, permission, ownership, and API-key behavior are preserved.
- [ ] Runtime role separation between API, worker, scheduler, and runner is preserved.
- [ ] Docker socket access remains isolated to the runner service.
- [ ] Sensitive values are not logged or exposed.
- [ ] Frontend API calls match backend routes.
- [ ] Documentation reflects user-visible or operator-visible changes.

## Screenshots

Add screenshots or recordings for frontend changes.

## Breaking change notes

Describe migration steps, changed commands, changed environment variables, schema changes, or deployment changes.

Write `None` if this is not a breaking change.

## Security notes

Describe any impact on shell execution, SSH credentials, encrypted fields, API keys, sessions, password reset, webhooks, backup/import, Docker runner access, or deployment posture.

Write `None` if there is no security impact.

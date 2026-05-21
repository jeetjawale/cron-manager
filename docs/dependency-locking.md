# Backend Dependency Locking

This project uses:

- `backend/requirements.in` for direct runtime Python dependencies.
- `backend/requirements-dev.in` for direct development and test dependencies.
- `backend/requirements.lock` for pinned runtime Python installs.
- `backend/requirements-dev.lock` for pinned development and CI Python installs.
- `frontend/package-lock.json` for frontend npm dependency locking.

## Current Decision

Use backend lockfiles for CI and Docker installs.

Reasoning:

- The backend is an application, so reproducible deployment installs matter.
- Direct dependencies should stay readable in `.in` files.
- Generated `.lock` files capture transitive dependency versions.
- CI verifies lockfiles so they do not drift from the source `.in` files.

## Updating Backend Locks

Install `pip-tools`, edit the appropriate `.in` file, then regenerate locks:

```bash
python -m pip install pip-tools
make requirements-lock PYTHON=python
```

Check lock freshness without intentionally changing dependencies:

```bash
make requirements-lock-check PYTHON=python
```

`backend/requirements.txt` and `backend/requirements-dev.txt` remain as
compatibility files for tools that expect those names, but CI and Docker install
from the `.lock` files.

## Frontend Status

The frontend already has `frontend/package-lock.json`. CI and Docker builds use
`npm ci`, which installs exactly from the lockfile.

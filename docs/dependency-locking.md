# Backend Dependency Locking

This project currently uses:

- `backend/requirements.txt` for runtime Python dependencies.
- `backend/requirements-dev.txt` for development and test dependencies.
- `frontend/package-lock.json` for frontend npm dependency locking.

## Current Decision

Do not add a backend lockfile yet.

Reasoning:

- The backend is an application, not a published Python package.
- Runtime dependencies are already constrained in `backend/requirements.txt`,
  with a mix of exact pins and lower bounds.
- CI installs from `backend/requirements-dev.txt`, so backend dependency drift is
  visible in automated checks.
- Adding a lockfile without adopting a lock-generation workflow would create a
  file that is easy to let drift from the source requirements.

## When To Revisit

Add backend dependency locking before any of these become true:

- tagged releases are expected to be reproducible from source
- deployment artifacts need exact Python dependency provenance
- enterprise/government users require dependency review
- dependency updates become risky or hard to audit
- multiple production deployments need identical Python environments

## Recommended Future Approach

Use `pip-tools`:

```bash
python -m pip install pip-tools
pip-compile backend/requirements.in -o backend/requirements.txt
pip-compile backend/requirements-dev.in -o backend/requirements-dev.txt
```

That would require splitting the current requirements into source `.in` files
and generated pinned `.txt` lock outputs.

If this route is adopted later:

- mark generated files clearly
- update `CONTRIBUTING.md`
- update GitHub Actions to install from the generated locked files
- configure Dependabot for the chosen source files
- document the update workflow in `RELEASE_PROCESS.md`

## Frontend Status

The frontend already has `frontend/package-lock.json`. CI and Docker builds use
`npm ci`, which installs exactly from the lockfile.

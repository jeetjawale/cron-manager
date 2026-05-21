.PHONY: backend-install frontend-install db-migrate db-reset test-db-migrate backend-dev backend-prod worker scheduler scheduler-dev runner frontend-dev frontend-lint frontend-build frontend-e2e compose-build compose-up compose-down compose-migrate test-bash test-py test-py-testdb test-py-devdb test-db-ensure test-py-local test-prod-smoke test-prod-integration lint-py fmt-py-check requirements-lock requirements-lock-check verify clean-generated

# Load .env file if it exists
ifneq (,$(wildcard .env))
include .env
export $(shell sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p' .env)
endif

BASE_URL ?= http://localhost:5000
BACKEND_DIR := backend
FRONTEND_DIR := frontend
PYTHON ?= python3
VENV_DIR := $(BACKEND_DIR)/venv
VENV_PYTHON := $(VENV_DIR)/bin/python
VENV_PIP := $(VENV_DIR)/bin/pip
VENV_PYTEST := $(VENV_DIR)/bin/pytest
BACKEND_PYTHON ?= $(shell if [ -x "$(BACKEND_DIR)/venv/bin/python" ]; then printf 'venv/bin/python'; else printf '$(PYTHON)'; fi)
BACKEND_PYTEST ?= $(shell if [ -x "$(BACKEND_DIR)/venv/bin/pytest" ]; then printf 'venv/bin/pytest'; else printf 'pytest'; fi)
BACKEND_RUFF ?= $(shell if [ -x "$(BACKEND_DIR)/venv/bin/ruff" ]; then printf 'venv/bin/ruff'; else printf 'ruff'; fi)
TEST_DB_URL ?= $(if $(TEST_DATABASE_URL),$(TEST_DATABASE_URL),postgresql://cronmanager:example-password@localhost:5432/cronmanager_test)
PIP_TOOLS_CACHE_DIR ?= /tmp/pip-tools-cache

backend-install:
	cd $(BACKEND_DIR) && $(PYTHON) -m venv venv
	$(VENV_PIP) install -r $(BACKEND_DIR)/requirements-dev.lock

frontend-install:
	cd $(FRONTEND_DIR) && npm install

db-migrate:
	cd $(BACKEND_DIR) && $(BACKEND_PYTHON) scripts/run_migrations.py

db-reset:
	@test -n "$$DATABASE_URL" || (echo "DATABASE_URL is required" && exit 1)
	psql "$$DATABASE_URL" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
	cd $(BACKEND_DIR) && $(BACKEND_PYTHON) scripts/run_migrations.py

test-db-migrate: test-db-ensure
	@echo "Applying migrations to dedicated test database $(TEST_DB_URL)"
	cd $(BACKEND_DIR) && DATABASE_URL="$(TEST_DB_URL)" $(BACKEND_PYTHON) scripts/run_migrations.py

backend-dev:
	cd $(BACKEND_DIR) && DEBUG=true RUN_SCHEDULER=false WORKER_MODE=inline SHELL_RUNNER=local FIELD_ENCRYPT_KEY=example-dev-field-key-do-not-use $(BACKEND_PYTHON) app.py

backend-prod:
	cd $(BACKEND_DIR) && DEBUG=false WORKER_MODE=external RUN_SCHEDULER=false $(BACKEND_PYTHON) app.py

worker:
	cd $(BACKEND_DIR) && DEBUG=false WORKER_MODE=external $(BACKEND_PYTHON) scripts/run_worker.py

scheduler:
	cd $(BACKEND_DIR) && DEBUG=false RUN_SCHEDULER=true WORKER_MODE=external $(BACKEND_PYTHON) scripts/run_scheduler.py

scheduler-dev:
	cd $(BACKEND_DIR) && DEBUG=true RUN_SCHEDULER=true WORKER_MODE=inline SHELL_RUNNER=local FIELD_ENCRYPT_KEY=example-dev-field-key-do-not-use $(BACKEND_PYTHON) scripts/run_scheduler.py

runner:
	cd $(BACKEND_DIR) && DEBUG=false WORKER_MODE=external $(BACKEND_PYTHON) scripts/run_runner.py

frontend-dev:
	cd $(FRONTEND_DIR) && npm run dev

frontend-lint:
	cd $(FRONTEND_DIR) && npm run lint

frontend-build:
	cd $(FRONTEND_DIR) && npm run build

frontend-e2e:
	cd $(FRONTEND_DIR) && npm run test:e2e

compose-build:
	docker compose build

compose-up:
	docker compose up -d

compose-down:
	docker compose down

compose-migrate:
	docker compose run --rm api python scripts/run_migrations.py

lint-py:
	cd $(BACKEND_DIR) && $(BACKEND_RUFF) check .

fmt-py-check:
	cd $(BACKEND_DIR) && $(BACKEND_RUFF) format --check .

requirements-lock:
	cd $(BACKEND_DIR) && PIP_TOOLS_CACHE_DIR="$(PIP_TOOLS_CACHE_DIR)" $(PYTHON) -m piptools compile --strip-extras --resolver=backtracking --output-file requirements.lock requirements.in
	cd $(BACKEND_DIR) && PIP_TOOLS_CACHE_DIR="$(PIP_TOOLS_CACHE_DIR)" $(PYTHON) -m piptools compile --strip-extras --resolver=backtracking --output-file requirements-dev.lock requirements-dev.in

requirements-lock-check: requirements-lock
	git diff --exit-code -- $(BACKEND_DIR)/requirements.lock $(BACKEND_DIR)/requirements-dev.lock

test-db-ensure:
	@echo "Ensuring dedicated test database exists at $(TEST_DB_URL)"
	cd $(BACKEND_DIR) && TEST_DATABASE_URL="$(TEST_DB_URL)" $(BACKEND_PYTHON) scripts/ensure_test_db.py

test-bash:
	bash ./test_cronmanager.sh $(BASE_URL)

test-py:
	@test -n "$$TEST_DATABASE_URL" || (echo "TEST_DATABASE_URL is required. Refusing to guess because the pytest suite resets the target schema." && exit 1)
	@echo "Running pytest against TEST_DATABASE_URL=$$TEST_DATABASE_URL"
	@echo "WARNING: backend/tests resets the target schema before each run."
	cd $(BACKEND_DIR) && TEST_DATABASE_URL="$$TEST_DATABASE_URL" $(BACKEND_PYTEST) -q

test-py-testdb:
	@echo "Running pytest against dedicated test database $(TEST_DB_URL)"
	@echo "WARNING: backend/tests resets the target schema before each run."
	cd $(BACKEND_DIR) && TEST_DATABASE_URL="$(TEST_DB_URL)" $(BACKEND_PYTEST) -q

test-py-local: test-db-ensure
	@echo "Running pytest against ensured local test database $(TEST_DB_URL)"
	@echo "WARNING: backend/tests resets the target schema before each run."
	cd $(BACKEND_DIR) && TEST_DATABASE_URL="$(TEST_DB_URL)" $(BACKEND_PYTEST) -q

test-py-devdb:
	@echo "Running pytest against the main dev database from DATABASE_URL"
	@echo "WARNING: this will DROP and recreate the public schema in your dev database."
	@test -n "$$DATABASE_URL" || (echo "DATABASE_URL is required for test-py-devdb" && exit 1)
	cd $(BACKEND_DIR) && TEST_DATABASE_URL="$$DATABASE_URL" $(BACKEND_PYTEST) -q

test-prod-smoke:
	@test -n "$$DATABASE_URL" || (echo "DATABASE_URL is required for test-prod-smoke" && exit 1)
	cd $(BACKEND_DIR) && DEBUG=false RUN_SCHEDULER=false WORKER_MODE=external SHELL_RUNNER=docker ALLOW_UNSAFE_LOCAL_SHELL_FALLBACK=false UNSAFE_LOCAL_SHELL_FALLBACK_ACKNOWLEDGED=false COOKIE_SECURE=false FRONTEND_URL=http://localhost:5173 SKIP_SANDBOX_WARMUP=true DATABASE_URL="$$DATABASE_URL" JWT_SECRET_KEY="example-smoke-test-jwt-secret-1234" FIELD_ENCRYPT_KEY="example-smoke-test-field-key" $(BACKEND_PYTHON) scripts/production_smoke_check.py

test-prod-integration:
	@test -n "$$TEST_DATABASE_URL" || (echo "TEST_DATABASE_URL is required for test-prod-integration" && exit 1)
	@echo "Running destructive production-role integration check against TEST_DATABASE_URL=$$TEST_DATABASE_URL"
	@echo "WARNING: this resets the target schema and starts API, worker, runner, and scheduler subprocesses."
	cd $(BACKEND_DIR) && TEST_DATABASE_URL="$$TEST_DATABASE_URL" PROD_TEST_SHELL_RUNNER="$${PROD_TEST_SHELL_RUNNER:-local}" $(BACKEND_PYTHON) scripts/production_integration_check.py

verify: lint-py fmt-py-check test-py-local frontend-lint frontend-build frontend-e2e

clean-generated:
	rm -rf frontend/dist
	rm -rf backend/.pytest_cache
	rm -rf backend/__pycache__
	find backend -type d -name __pycache__ -prune -exec rm -rf {} +

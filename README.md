# CronManager

CronManager is a web application for scheduling jobs and monitoring their output. It supports shell commands, HTTP requests, SSH commands, and TCP port checks. Jobs can run on a cron schedule, on demand, through a webhook, or as steps in a pipeline.

## Run it locally with Docker Compose

1. Copy the example configuration.

   ```sh
   cp .env.example .env
   ```

2. In `.env`, set `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `FIELD_ENCRYPT_KEY`, and `INITIAL_ADMIN_BOOTSTRAP_TOKEN`. For a new installation, generate a separate value for each with `openssl rand -hex 32`. Keep the field encryption key with your backups so saved credentials remain readable.
3. Start the stack and check that the API can reach the database.

   ```sh
   docker compose up -d --build
   curl http://localhost:5501/api/health
   ```

4. Open [CronManager](http://localhost:5500), choose **Register**, and enter the bootstrap token to create the first admin account. Under **Jobs**, run the disabled **Hello World** example manually and open **Logs** to see its output. Enable the job when you want it to run on schedule.

Compose publishes the dashboard on port 5500, the API on 5501, and PostgreSQL on 5502. The default port mappings listen on all host interfaces. Anyone who can reach registration after the first account is created can register a regular account. For a local-only installation, prefix each host port mapping in `docker-compose.yml` with `127.0.0.1:`.

Use `docker compose logs -f worker runner` to follow a run and `docker compose down` to stop the stack. PostgreSQL stores its data in the `postgres-data` volume.

## How a job runs

The React dashboard sends requests through Nginx to the Flask API. A manual run, webhook, or scheduled trigger adds a request to the PostgreSQL queue. The worker claims the request and executes HTTP, SSH, and port checks directly. Shell jobs go to a separate runner that starts a disposable Docker container. The dashboard reads execution history and live output for each job.

The architecture guide covers the services, queues, and data model. The API reference covers authentication, job requests, and backup export and import. [Architecture](docs/architecture.md) · [API reference](docs/api.md)

## HTTPS deployment

Point your hostname at the Docker host, make ports 80 and 443 reachable, and start the Caddy overlay with your domain.

```sh
DOMAIN=cron.example.com docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build
```

## Local development

Use Python, Node.js, and a local PostgreSQL database. Set `DATABASE_URL` in `.env` to your development database, then install dependencies and apply migrations.

```sh
make backend-install frontend-install
make db-migrate
```

Run `make backend-dev` and `make frontend-dev` in separate terminals and open [the development dashboard](http://localhost:5173). Start `make scheduler-dev` in a third terminal to run jobs on schedule. In this mode shell commands execute on the development host. The frontend uses the Vite proxy by default and supports a separate API origin via `VITE_API_URL`.

## Checks

Set `TEST_DATABASE_URL` to a dedicated PostgreSQL test database. The Python and browser suites both reset its public schema. The browser suite also needs Chrome and the backend virtual environment created by `make backend-install`.

```sh
make test-py-local
make lint-py
npm --prefix frontend run lint
npm --prefix frontend run build
# Export TEST_DATABASE_URL in this shell before running Playwright.
npm --prefix frontend run test:e2e
```

[MIT license](LICENSE)

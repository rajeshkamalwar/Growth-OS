# Localhost runbook

## Scope and security boundary

This is the supported V1 runtime for continued development, demos, and local acceptance. It runs
one Growth OS web process and PostgreSQL on the same developer machine. It does not configure VPS
deployment, Nginx, TLS, public ingress, a scheduler, or external provider writes.

The supplied commands bind Uvicorn only to `127.0.0.1`. Do not replace that address with `0.0.0.0`
or expose port 8000 through a tunnel, router, container port, or public proxy. `X-Tenant-ID` selects
tenant context and enforces tenant boundaries, but it is not authentication. Production
authentication and authorization remain deferred and separately approval-gated.

## Prerequisites

- Python 3.12
- PostgreSQL 16 listening on loopback
- `make`
- Firefox for rendered-browser acceptance

On macOS with Homebrew, start PostgreSQL with:

```bash
brew services start postgresql@16
```

On Linux, use the distribution's PostgreSQL 16 package and local service manager. Keep PostgreSQL
on loopback and do not expose port 5432 publicly.

## First-time database setup

Create a dedicated local role and database. Run these commands from a trusted local shell. Choose a
local-only password and do not commit it:

```bash
createuser --pwprompt growth_os
createdb --owner=growth_os growth_os
cp .env.example .env
```

Set the matching URL in `.env`:

```dotenv
GROWTH_OS_ENVIRONMENT=local
GROWTH_OS_LOG_LEVEL=INFO
GROWTH_OS_DATABASE_URL=postgresql+asyncpg://growth_os:LOCAL_PASSWORD@127.0.0.1:5432/growth_os
```

The populated `.env` is ignored by Git. Do not paste its database URL into logs, screenshots, issue
trackers, or committed files.

## Install and start

Install once:

```bash
make install
```

Then start Growth OS with one command:

```bash
make local
```

`make local` runs `alembic upgrade head` and starts Uvicorn at `127.0.0.1:8000`. Static HTML, CSS,
and JavaScript customer assets are packaged with the application and served by FastAPI. No separate
asset build or web server is required.

For source reload during development, use `make dev` after `make migrate`.

## Browser and health URLs

- Application: <http://127.0.0.1:8000/> (opens onboarding for an incomplete/new saved workspace, or the dashboard for a configured saved workspace)
- Business setup and memory: <http://127.0.0.1:8000/onboarding>
- Dashboard/reporting: <http://127.0.0.1:8000/dashboard>
- Website intelligence: <http://127.0.0.1:8000/website-intelligence>
- GEO/AEO: <http://127.0.0.1:8000/geo-intelligence>
- Social strategy: <http://127.0.0.1:8000/social-strategy>
- Backlink/competitive intelligence: <http://127.0.0.1:8000/authority-opportunities>
- Orchestrator: <http://127.0.0.1:8000/growth-orchestrator>
- Liveness: <http://127.0.0.1:8000/health>
- Database readiness: <http://127.0.0.1:8000/ready>
- API documentation: <http://127.0.0.1:8000/docs>

Business memory, approvals, audit events, action history, report history, and deduplication state are
PostgreSQL-backed API data surfaced by onboarding and the customer pages. They persist when the web
process stops or restarts.

## Shutdown and restart

Press `Ctrl-C` in the terminal running `make local`. Restart with the same command:

```bash
make local
```

Stopping the application does not stop or erase PostgreSQL. To stop PostgreSQL on Homebrew after the
application has stopped:

```bash
brew services stop postgresql@16
```

## Migrations and checks

```bash
make migrate
.venv/bin/alembic current
.venv/bin/alembic check
.venv/bin/alembic upgrade head --sql > /dev/null
```

Do not downgrade a database containing meaningful local demo data merely to test rollback. Prefer an
application rollback while retaining the additive schema. Migration downgrade tests belong on an
explicitly disposable database with a verified backup.

## Tests

Use a separate disposable PostgreSQL database for the PostgreSQL integration suite. Never point
`GROWTH_OS_TEST_DATABASE_URL` at the development, staging, production, or an unknown database.

```bash
createdb --owner=growth_os growth_os_test
GROWTH_OS_TEST_DATABASE_URL='postgresql+asyncpg://growth_os:LOCAL_PASSWORD@127.0.0.1:5432/growth_os_test' \
  .venv/bin/pytest
```

Run all non-test quality gates with:

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/pip-audit
git diff --check
```

## Expected failure behavior

- `/health` remains a process-liveness response when PostgreSQL is unavailable.
- `/ready` returns `503` and reports the database check as failed when PostgreSQL is unavailable.
- Malformed requests return bounded validation errors without database exception details.
- Cross-tenant requests are non-disclosing and rejected by the tenant boundary.
- Approval-required actions cannot bypass approval state transitions.
- Social publishing, outreach, backlink creation, spending, and other external writes do not occur
  unless a separately authorized integration and approval path is present.

## Troubleshooting

**`/ready` returns 503**

Confirm PostgreSQL is running and the URL in `.env` names the intended local database:

```bash
pg_isready -h 127.0.0.1 -p 5432
.venv/bin/alembic current
```

**Port 8000 is already in use**

Stop the previous local Growth OS process. Do not work around this by binding publicly.

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

**Migration fails**

Preserve the error output, confirm the database identity, and run `.venv/bin/alembic current`. Do
not stamp, drop, or rewrite the database to silence a migration error.

**Assets return 404**

Reinstall the current checkout with `make install`. The wheel includes `growth_os/web_assets`.

## Intentional local data reset

This permanently deletes the named local development database. Stop Growth OS first. The commands
below pin PostgreSQL to loopback and abort unless the connected database reports the exact name
`growth_os`. Preserve any wanted demo data with `pg_dump` before reset. Never run this procedure
against an unknown, shared, staging, or production database.

```bash
test "$(psql --host=127.0.0.1 --username=growth_os --dbname=growth_os \
  --tuples-only --no-align --command='select current_database()')" = growth_os
pg_dump --host=127.0.0.1 --username=growth_os --dbname=growth_os \
  --format=custom --file=growth_os-local-backup.dump
dropdb --host=127.0.0.1 --username=growth_os growth_os
createdb --host=127.0.0.1 --username=growth_os --owner=growth_os growth_os
make migrate
```

Delete the backup only after confirming the reset database works and no retained data is needed.

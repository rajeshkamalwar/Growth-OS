# Self-hosted VPS deployment

## Status and scope

This is the V1 deployment runbook for a single self-hosted VPS. It prepares a release but does not
authorize production deployment. GitHub hosted CI is optional and externally blocked; local gates,
the reviewed checkpoint, and the operator-controlled VPS workflow are the release evidence.

External connector writes, publishing, outreach, account changes, spending, and production actions
remain separately approval-gated.

## Readiness blockers

The artifacts are locally validated, but VPS deployment readiness remains blocked until an approved
Linux staging host proves systemd startup/reboot, Nginx configuration, public HTTPS, firewall rules,
off-host backup restore, monitoring, and the smoke/browser procedures. The current tenant header is
not authentication. Production internet exposure also remains blocked until the separately
approval-gated authentication/authorization boundary is implemented and security-reviewed.

## Minimal architecture

- One Ubuntu 24.04 LTS VPS with systemd.
- Python 3.12 and a dedicated virtual environment at `/opt/growth-os/venv`.
- PostgreSQL 16, preferably on the same private host for V1. It must listen only on loopback or a
  private network and use a dedicated least-privilege application role.
- One Uvicorn process bound to `127.0.0.1:8000`, supervised by systemd.
- Nginx terminates HTTPS and proxies to Uvicorn.
- Let's Encrypt or an equivalent trusted certificate authority provides TLS.

Kubernetes, containers, microservices, Redis, Temporal, and separate worker hosts are not required
by the current V1 codebase. The repository contains no continuous scheduler or separate worker
entry point. Monitoring/orchestrator cycles are currently API-triggered and run in the web process.

## Capacity and storage

Start with 2 vCPU, 4 GiB RAM, and 40 GiB SSD. Reserve at least 10 GiB free after the operating
system, release files, virtual environment, PostgreSQL data, logs, and temporary backup space.
Monitor database growth and free space; increase storage before sustained free space drops below
20%. Current static assets ship inside the wheel and need no object storage or separate web root.

## Required environment

Install `deploy/env/growth-os.env.example` as `/etc/growth-os/growth-os.env`, replace the database
password, and set permissions to `root:root` mode `0600`. Never place the populated
file in Git, shell history, unit files, logs, or command output.

Required application settings:

- `GROWTH_OS_ENVIRONMENT=production`
- `GROWTH_OS_LOG_LEVEL=INFO`
- `GROWTH_OS_DATABASE_URL=postgresql+asyncpg://...`

`GROWTH_OS_EXPECTED_DATABASE` is an operational guard used by the preflight script. The application
ignores unknown settings. Rotate database credentials by updating the protected environment file,
testing `/ready`, and restarting the service. Do not share the PostgreSQL superuser account with the
application.

## Operating-system preparation

```bash
sudo apt-get update
sudo apt-get install -y python3.12 python3.12-venv nginx postgresql-16 postgresql-client-16 curl
sudo useradd --system --home /opt/growth-os --shell /usr/sbin/nologin growth-os
sudo install -d -o root -g growth-os -m 0750 /opt/growth-os /opt/growth-os/releases
sudo install -d -o root -g root -m 0700 /etc/growth-os
```

Allow inbound TCP 22 only from operator addresses and TCP 80/443 publicly. Do not expose ports
5432 or 8000 publicly. Use the VPS provider firewall plus the host firewall.

## Release installation from a wheel

Build the wheel from the reviewed commit in a trusted environment, transfer the wheel plus
`alembic.ini`, `migrations/`, `deploy/`, and the commit identifier to a new immutable release
directory. Verify the transfer checksum before use.

```bash
RELEASE_ID=<reviewed-commit>
sudo python3.12 -m venv /opt/growth-os/venv
sudo /opt/growth-os/venv/bin/pip install --upgrade pip
sudo /opt/growth-os/venv/bin/pip install "/opt/growth-os/releases/${RELEASE_ID}/dist/growth_os-0.1.0-py3-none-any.whl"
sudo chown -R root:growth-os /opt/growth-os
sudo chmod -R o-rwx /opt/growth-os
sudo ln -sfn "/opt/growth-os/releases/${RELEASE_ID}" /opt/growth-os/current
```

Do not run the application from a mutable source checkout. Keep at least the current and previous
release directories and record their wheel checksums and migration revisions.

## Database backup and migration

Before every production migration:

1. Confirm the database name and host are the intended target.
2. Take a timestamped `pg_dump --format=custom` backup and verify that `pg_restore --list` reads it.
3. Record `alembic current` and the deployed commit.
4. Run `deploy/scripts/preflight.py` from the release virtual environment.
5. Run `alembic upgrade head` from `/opt/growth-os/current` with the protected environment loaded.
6. Run `alembic current` and `alembic check`.
7. Start or restart the application only after migration succeeds.

Example operator flow, with secrets loaded by a root shell rather than printed:

```bash
set -a
. /etc/growth-os/growth-os.env
set +a
cd /opt/growth-os/current
PATH=/opt/growth-os/venv/bin:$PATH /opt/growth-os/venv/bin/python deploy/scripts/preflight.py
/opt/growth-os/venv/bin/alembic current
/opt/growth-os/venv/bin/alembic upgrade head
/opt/growth-os/venv/bin/alembic check
```

Migration `20260825_0015` is additive and uses bounded lock and statement timeouts. Its downgrade
removes only the two enum-integrity checks. Never downgrade a migration that drops or transforms
meaningful data without a separately approved recovery plan and verified backup.

## Service and reverse proxy

Install `deploy/systemd/growth-os.service` in `/etc/systemd/system/`, then run `systemctl daemon-reload`
and `systemctl enable growth-os`. The service uses a non-login account, binds only to loopback,
restarts on failure, drains with SIGTERM, starts on reboot, and writes stdout/stderr to journald.

Replace the domain in `deploy/nginx/growth-os.conf`, install it in Nginx, obtain a certificate, and
validate with `nginx -t` before reload. HTTPS is mandatory in staging and production. Configure
certificate renewal and alert if renewal fails. Nginx is the only public application listener.

The current application provides:

- `GET /health`: process liveness, independent of PostgreSQL.
- `GET /ready`: readiness, returning 200 only when PostgreSQL responds.

Use `/health` for process monitoring and `/ready` to decide whether the instance should receive
traffic. Static HTML, CSS, and JavaScript are package resources served by FastAPI through Nginx.

## Logging and monitoring

Uvicorn access/error output is captured by journald. Retain at least 14 days locally, forward logs
off-host when available, and alert on repeated restarts, `/ready` failures, HTTP 5xx rates, disk
pressure, PostgreSQL connection failures, backup failures, and TLS renewal failures. Never log the
database URL, environment file, request credentials, or future provider secrets.

`GROWTH_OS_LOG_LEVEL` is reserved application configuration; the current application has no custom
domain logging pipeline. Uvicorn emits access and error logs at its service-configured defaults.
Production readiness requires confirming retention and alert delivery on staging rather than merely
confirming that journald contains entries.

## Backups

- Daily encrypted PostgreSQL custom-format backups stored off-host.
- Retain at least 7 daily and 4 weekly backups for V1.
- Test restore into an isolated database before initial production release and at least monthly.
- Back up `/etc/growth-os` through a secrets-capable encrypted system, Nginx configuration, release
  manifests/checksums, and TLS account metadata. Do not treat the VPS disk as a backup.

## Staging smoke test

1. Restore a sanitized or empty database in staging.
2. Install the exact production candidate wheel and migration bundle.
3. Run preflight, migrations, `alembic check`, and `deploy/scripts/smoke.sh` against loopback.
4. Run the smoke script against the HTTPS staging domain.
5. Exercise onboarding and the seven customer pages in a real browser.
6. Restart the systemd service and verify `/health`, `/ready`, and persisted data remain available.
7. Reboot staging and verify PostgreSQL, Nginx, and Growth OS start automatically.

## Production smoke test

Production deployment requires explicit approval. After approval and deployment, use only read-only
checks initially: systemd state, Nginx configuration, `/health`, `/ready`, all customer page GETs,
TLS validity, logs, and database revision. Any onboarding mutation, monitoring cycle, connector call,
publishing, outreach, account change, or external write remains separately approval-gated.

## Application rollback

If the new application fails but its migration is backward-compatible:

1. Stop Growth OS.
2. Point `/opt/growth-os/current` to the previous release.
3. Reinstall the previous wheel into the virtual environment or use a versioned environment.
4. Start the service and run health/readiness and read-only smoke checks.
5. Preserve logs and record the rollback.

## Migration rollback and recovery

Prefer application rollback without database downgrade. If the exact migration downgrade is approved
and proven safe, stop the application, confirm the database identity, take a fresh backup, run
`alembic downgrade -1`, verify the resulting revision and data, then start the compatible previous
application. If migration or restore fails, keep the service stopped, preserve the failed database,
restore into a new database, validate it, and switch the protected database URL only after approval.

## Release checklist

- Reviewed commit and wheel checksum recorded.
- Local PostgreSQL, browser, package, migration, lint, type, and security gates pass.
- Staging migration and HTTPS smoke tests pass.
- Backup and restore test passes.
- Firewall exposes only 22/80/443 as intended.
- Service account and environment-file permissions are least privilege.
- systemd restart and reboot behavior pass.
- Nginx and TLS renewal checks pass.
- External connectors and all external writes remain disabled or approval-gated.
- Explicit production deployment approval is recorded.

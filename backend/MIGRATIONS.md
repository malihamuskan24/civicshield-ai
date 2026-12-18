# Database Migrations

CivicShield uses Alembic with the SQLAlchemy models under `app/models`.

Run commands from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
.\.venv\Scripts\python.exe -m alembic -c alembic.ini current
.\.venv\Scripts\python.exe -m alembic -c alembic.ini downgrade base
```

Alembic reads the centralized DB_* PostgreSQL settings from the application
environment/settings. Existing deployments may instead set legacy
`DATABASE_URL`; when both are present, `DATABASE_URL` takes precedence.

## Existing databases

The baseline revision `20261218_2200` represents the schema currently created by
the application. An existing database should only be stamped when its tables,
columns, constraints, indexes, and pgvector usage have been verified against
that baseline:

```powershell
.\.venv\Scripts\python.exe -m alembic -c alembic.ini stamp 20261218_2200
```

Do not run `upgrade head` or `stamp` against an existing database until
compatibility has been checked. Stamp adds only Alembic's version marker and
does not recreate application tables.

## Disposable databases

Create a separate PostgreSQL database for upgrade/downgrade tests, set
DB_* settings (or legacy `DATABASE_URL`) to that database, and run upgrade and downgrade there. A
downgrade to `base` drops the application tables and is therefore not safe for
the project database.

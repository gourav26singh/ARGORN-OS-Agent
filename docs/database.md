# AURIC Database Setup

AURIC uses MySQL 8.x as its only application database. SQLite is not a supported fallback.

## Configure

Copy `.env.example` to `.env` and set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`. The configured MySQL user needs permission to use the development database. Keep `DB_PASSWORD` out of source control.

Create the database and account in MySQL using an administrator account, then run:

```powershell
venv\Scripts\python scripts\setup_database.py --apply
venv\Scripts\python scripts\health_check.py
```

`setup_database.py --apply` is the explicit schema setup operation. The desktop application checks connectivity and schema revision but never creates tables or silently switches databases.

Use a separate database such as `auric_db_test` for integration tests. Never point tests at a production database.

## Recovery

Authentication, missing database, and unavailable service errors are shown without credentials. Start the `MySQL80` service and correct the `DB_*` values, then rerun the setup command.

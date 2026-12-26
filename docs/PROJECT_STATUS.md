# AURIC Project Status

## Completed

- Existing desktop UI, local intent classifier, provider wrappers, Windows operations, voice layer, and core orchestration inspected.
- Phase 1 foundation: SQLAlchemy 2.x with PyMySQL, bounded connection pooling, MySQL-only settings, normalized foundation models, explicit setup and health-check scripts, and safe database error messages.
- Existing memory, preferences, task history, and activity services now use the shared MySQL service.

## In Progress

- Desktop startup health status and non-blocking database initialization.
- Structured secret-redacted application logging.

## Pending

- Alembic revision files and production migration workflow.
- Neural dataset expansion, Guardian wiring, full agent/workflow architecture, memory retrieval, voice threading, UI feature completion, and packaging.

## Known Issues

- The local `.env` must contain a valid MySQL account before the app can persist data.
- Existing live-desktop scenario tests still expect SQLite and require migration to isolated MySQL test databases.

## Next

Complete desktop database health wiring, run foundation tests against `DB_TEST_NAME`, then implement the Neural Engine and Guardian boundaries.

# ADR-003: SQLite Development Database

- Status: Accepted
- Date: 2026-11-30

Use the Python-maintained `sqlite3` standard-library driver and `data/pmt-development.db`. Connections enable foreign keys and bounded busy waits. Numbered SQL migrations are applied once and recorded in `SchemaMigrations`; operations are performed by the repository, not by manually editing the DB. Local databases and journals are ignored by Git. SQLite is the local verification store only and is not an implicit Azure SQL schema migration.

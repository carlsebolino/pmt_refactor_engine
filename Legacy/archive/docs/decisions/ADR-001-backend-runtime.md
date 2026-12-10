# ADR-001: Backend Runtime

- Status: Accepted for local prototype
- Date: 2026-11-30

## Context

The existing product is a vanilla HTML/CSS/JavaScript prototype. The inspected Windows environment has Python 3.12.10 and SQLite 3.49.1, but no Node.js/npm or .NET SDK. The project had no backend or dependency manifest. The local solution must be runnable without global packages and keep the source readable.

## Decision

Use Python 3.12 standard-library `http.server`, `sqlite3`, `zipfile`, and XML parsing. Keep domain validation in `backend/services.py` and `backend/domain.py`; keep SQL in `backend/sqlite_repository.py`; use checked-in, numbered SQLite SQL migrations tracked in `SchemaMigrations`; test with `unittest` and temporary SQLite databases. No third-party package installation is required.

## Consequences

The runtime is immediately available and lightweight, and SQLite access stays server-side. The tradeoff is that this prototype owns a small HTTP/router and migration runner rather than using a larger web framework or external migration product. It lacks framework-provided OpenAPI generation, production authentication, robust background jobs, and deployment hardening. Those limitations are documented; do not treat this local server as a production Azure API. Revisit the runtime if requirements for managed hosting, identity, throughput, or supported migration tooling change.

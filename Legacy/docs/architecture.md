# Architecture

## Current Local System

```text
Browser (vanilla HTML/CSS/JS)
  -> HTTP/JSON, /api/v1, development role header
Local Python HTTP API (stdlib http.server)
  -> application service / domain validation
SQLite repository (stdlib sqlite3)
  -> active session database (data/session/pmt-demo-session.db)
Immutable baseline (data/baseline/pmt-demo-baseline.db)
  -> copied once when a fresh demo starts; never opened for writes
```

The immutable baseline is built explicitly from Excel and is the normal seed source. At fresh demo startup, the app verifies the baseline read-only, copies it to a disposable session DB, then serves that session DB only. Every create/edit/transition/priority/reject/delete affects only the session. Restarting with `start_demo.py` resets; `resume_demo.py` reopens the prior session. The source workbook is not needed at runtime.

The API serves the current HTML and only the `src/` and `UI_DEV/` asset paths. It refuses to serve the workbook, backend source, baseline/session DBs, and other project files. Browser activity reads/writes go through the API client and activity/reference services; SQL is confined to `backend/sqlite_repository.py` behind the `ActivityRepository` Protocol. Attachment metadata endpoints remain available through the API. Excel parsing/mapping is used only by the explicit baseline builder. The `pmtLocal` browser collection remains an explicit legacy migration source, not a normal source.

The existing Grundfos layout, role switcher, lifecycle, table/dashboard views, prioritization, comparison, theme, and relative asset paths remain. The primary activity store is SQLite. The prior `pmtLocal` collection is available only through the explicit migration adapter. Theme and Where Used UI-only state use sessionStorage.

## Trust And Ownership

The local API listens on loopback by default. The `X-Development-Role` header is accepted only when `APP_ENVIRONMENT=Development` and `DEVELOPMENT_AUTH_ENABLED=true`; this is deliberately not authentication. Outside Development, data routes fail closed with 503 until a production identity provider is configured. Backend application services enforce role and lifecycle rules regardless of UI visibility.

The baseline owns accepted seed data and its manifest. The session DB owns temporary operational changes, versions, lifecycle/priority history, and audit. Source/legacy markers remain informational in Demo mode. The UI never reads either SQLite file. SQLite file access and connections belong to the repository adapter.

## Target Azure Shape

```text
Azure-hosted browser
  -> HTTPS/JSON
Authenticated Azure-hosted API
  -> domain/application services
Repository interface
  -> authenticated private Azure SQL connection
```

The browser and service contract should not change when the SQLite repository is replaced. Reporting consumers should later use a governed API or reporting data product; enterprise reference data may later be sourced from Snowflake or another governed source. Operational ownership remains behind the backend API. No Snowflake, Power BI, synchronization, or Azure infrastructure code is included.

## Current Boundaries And Limitations

- The API currently combines HTTP routing and static frontend hosting for a compact local setup.
- `sqlite3` is the only persistence driver. Numbered SQL files and `SchemaMigrations` provide repeatable local schema changes.
- Fresh demo startup requires a verified baseline; the source Excel file is not a runtime dependency.
- `start_demo.py` always resets the session; `resume_demo.py` is the explicit non-resetting developer mode.
- Development roles are labels, not authenticated people. Audit actor fields currently contain the selected role.
- Reference classifications are served from backend configuration; PMT reference values are empty until an approved source is supplied.
- Attachment metadata is modeled; file upload/storage is not implemented.
- API filters, pagination, sorting, RFC 9457-style problems, and ETags are documented in [api-contract.md](api-contract.md).

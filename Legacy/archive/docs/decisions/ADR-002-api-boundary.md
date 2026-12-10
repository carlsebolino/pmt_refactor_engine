# ADR-002: Browser/API Boundary

- Status: Accepted
- Date: 2026-11-30

The browser communicates through versioned JSON services and contains no SQL or SQLite access. The API hosts the page only for local convenience; static serving is allowlisted to the UI HTML and `src/`/`UI_DEV/` assets. Database, workbook, backend code, and project files are not static assets. Activity validation and authorization are repeated on the backend. Excel is uploaded explicitly to the import endpoint and parsed only server-side.

The existing single HTML remains the visual shell to avoid a risky UI rewrite. API client, activity/reference/attachment services, runtime configuration, and browser migration/state adapters are separate readable scripts. Azure SQL replacement stays behind the backend repository boundary.

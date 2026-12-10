# ADR-006: Legacy Excel Import

- Status: Accepted
- Date: 2026-11-30

Legacy import is an explicit Admin action. The backend reads the first worksheet, matches normalized header names, stores raw source-row JSON for audit, maps supported fields, and marks activities read-only. Existing legacy IDs skip idempotently; an ID already owned by a local activity is reported as failed without overwrite. Each attempt records a `LegacyImports` summary and `LegacyImportRows` outcomes. Workbook bytes are never served by the application or written back.

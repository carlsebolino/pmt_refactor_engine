# ADR-005: Optimistic Concurrency

- Status: Accepted
- Date: 2026-11-30

Activities use integer `Version`, starting at 1. Mutating requests use `If-Match: "<version>"`; the SQLite repository updates with ID and expected-version predicates and increments the version in the same transaction. A missed predicate returns 409. Activity reads include ETag/version. The UI shows a reload/cancel decision and never silently overwrites stale data. Azure SQL may map this API token to `rowversion` behind its repository implementation.

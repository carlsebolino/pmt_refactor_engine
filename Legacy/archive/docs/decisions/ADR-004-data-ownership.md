# ADR-004: Data Ownership

- Status: Accepted
- Date: 2026-11-30

The backend API owns operational activities, validation, authorization, history, versions, migration audit, and normalized related records. Excel import records are immutable snapshots with `Source=LegacyExcel` and `IsLegacy=1`; local browser-migrated/new activities use `Source=Local`. The workbook is never written. Browser `pmtLocal` is a one-time explicit migration source, not a normal data store. No external system owns or writes these records in this prototype.

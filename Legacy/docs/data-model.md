# Data Model

SQLite schema is created by numbered migrations in `backend/migrations/`; foreign keys are enabled for every connection. IDs are the existing MA IDs. UTC timestamps are ISO-8601 UTC strings with a `Z` suffix. Activity `Version` starts at 1 and increments on every successful edit or state transition.

## Operational Tables

- `MaintenanceActivities`: activity scalar fields from the existing `FIELDS` attribute master, lifecycle, priority status, source, legacy-origin marker, soft-delete marker, audit fields, concurrency version, and legacy-import identity. `IsLegacy` records provenance; it does not make an activity read-only inside Demo mode.
- `MaintenanceActivityProductNumbers`: one row per affected product number.
- `MaintenanceActivityFunctions`, `MaintenanceActivityDivisions`, `MaintenanceActivityPmts`, `MaintenanceActivityProductLines`: normalized multi-valued values, unique per activity and value. `Scope` remains a human-readable snapshot; product-number filters use the normalized table.
- `MaintenanceActivityPeopleRoles`: rows for entered people/roles. Existing free-text people/roles are retained as role labels until a structured UI is agreed.
- `MaintenanceActivityResources`: generic resource type, description, quantity, and unit; no business-specific resource taxonomy is imposed.
- `MaintenanceActivityAttachments`: metadata only, including business-case flag and reference; no file bytes are stored.
- `MaintenanceActivityLifecycleHistory`: from/to stages, actor, timestamp, and resulting version.
- `MaintenanceActivityPriorityHistory`: decision, status, comment, actor, timestamp, and resulting version.
- `MaintenanceActivityReferenceSnapshots`: creation-time display snapshots for classifications and related reference values.
- `LegacyImports` and `LegacyImportRows`: import summary and raw-row JSON, outcome, and row-level error. Unknown workbook columns remain in audit JSON rather than the operational activity table.
- `LocalStorageMigrations`: persisted migration summaries and row outcomes.
- `SchemaMigrations`: applied migration filenames and timestamps.

## Keys, Rules, Indexes

`MaintenanceActivities.Id` is the primary key and import identity. Related tables use `(MaintenanceActivityId, value)` primary/unique keys and foreign keys. Lifecycle, priority, source, booleans, and version have checks. Deleted rows remain for audit but are omitted from normal reads. Indexes cover lifecycle, prioritization status, source/legacy, update time, product number, and history lookup.

Exactly one responsible PMT is required for new local activities; `ResponsiblePMT` stores the selected value and the normalized related table stores the involved PMT list. Existing legacy values are imported without imposing new mandatory-field rules.

## Value Mappings

The API domain maps existing UI names to persisted names, e.g. `purpose1` → `PurposeLevel1`, `function` → `InitiatingFunction`, `saving` → `EstimatedSavingRunrate`, `driver` → `ActivityDriver`, and `priority` → `PrioritizationStatus`. Related arrays are written transactionally to their own tables, never comma-joined in SQLite. Current scope text is split into normalized product numbers on commas/semicolons; each token is trimmed and deduplicated.

## Ownership

`data/baseline/pmt-demo-baseline.db` is the accepted, immutable seed and is opened read-only after construction. `data/session/pmt-demo-session.db` is the only database used by the Demo API; all mutations, including edits/deletes of LegacyExcel-origin activities, affect the session copy only. A fresh demo replaces the session from baseline; resume mode reopens the existing session. User-created and migrated browser records carry `Source=Local`; seeded rows retain `Source=LegacyExcel`, `IsLegacy=1` as informational metadata in Demo mode. Outside Demo mode, the centralized policy defaults legacy-origin records to read-only. Reference values are currently backend configuration, not enterprise master data. No schema or code is added for Snowflake or Power BI.

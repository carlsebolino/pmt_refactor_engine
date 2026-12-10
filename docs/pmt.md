# Product Maintenance Tool

The PMT feature extends the GF_PMTT Flask starter with Maintenance Activity creation, portfolio views, lifecycle management, prioritization, and comparison.

## Development data

PMT records include deterministic in-process legacy-style fixtures and browser-persisted local Maintenance Activities. Server fixtures reset with Flask; browser local activities remain until browser storage is cleared and are re-synchronized after restart. This is temporary and not operational persistence.

## Role switching

Only `APP_ENV=development` exposes the role selector:

- User: create, search, filter, view, and dashboard access; no edit or mature actions.
- PMT Member: all User capabilities, edit/enrich, and mature IL1-IL5 except IL2 to IL3 approval.
- Admin: PMT Member capabilities plus prioritization, reject/backlog decisions, deletion of rejected activities, promotion, and comparison.

Outside Development, role switching is forbidden and routes fail closed. Entra role mapping is future work and is not configured by this rebuild.

## Main routes

- `/pmt/` landing
- `/pmt/activities/create` create a Maintenance Activity
- `/pmt/portfolio` table/dashboard portfolio
- `/pmt/activities/<id>` detail
- `/pmt/activities/<id>/edit` PMT Member/Admin edit
- `/pmt/mature` exact-ID lifecycle workflow
- `/pmt/prioritization` Admin queue and decisions
- `/pmt/compare` comparison of two Maintenance Activities

## Shared filters

The top-bar filter panel is available in the portfolio and prioritization queue. Applying filters
stores them in the current signed Flask session, so they remain in effect when moving between
these views or between the portfolio table and dashboards. Clear all removes the shared filters.
The prioritization queue additionally shows only IL2 activities; a conflicting lifecycle filter
therefore produces an empty queue. Dashboard counts use the same filtered activities.

## Lifecycle stages

- IL1.1 Describe
- IL1.2 Backoffice Review
- IL1.3 Functional Review
- IL2 Prioritization & Planning
- IL3 Detailing
- IL4 Implementation
- IL5 Completed

Older IL1 records are treated as IL1.1.

## Workbook field structure

The form follows the Description, Resources, Time, Financials, and Status sections from
`PMT - Activity Data points, -Phases & -Types.xlsx`, sheet `Activity phases & Data_v2`. Purpose
choices come from rows 4–23 of `Activity purpose`. The workbook is a design reference, not a
runtime dependency. Existing legacy labels and `MA-` identifiers are retained as historical data.

Required fields depend on phase and Simple/Complex classification. Division, PMT, and product line
are required by IL1.2; Complex activities additionally need functions, impact figures, cost of
hours, and planning dates at their indicated phases. An attachment is optional at IL1.1 and treated
as required for Complex activities from IL1.2 because the workbook marks it mandatory overall but
does not identify a later mandatory phase. Cost-out requires estimated savings; Purchasing requires
an explicit MPI relevance answer, including No. Finance approval is optional. Field update locks
are enforced server-side where the workbook explicitly says updates are not possible.

The workbook marks functional-role requirements, divisional splits, the priority-score calculation,
and some later updates as conditional, TBD, or uncertain. These are not inferred as hard rules.
Attachment handling remains metadata only. Previously stored local activities with old purpose
labels may require a reviewed migration before restoration or editing; legacy labels are not
silently reclassified.

## Browser persistence

Successfully created local Maintenance Activities and Where Used prototype requests are stored in browser localStorage. Theme preference is also persistent. Legacy seed activities remain read-only and cannot be edited, matured, prioritized, or deleted. Browser synchronization is a prototype: subsequent edits and lifecycle decisions are not guaranteed to survive a Flask restart.

## Self-service routes

- `/pmt/where-used`
- `/pmt/analysis-progress`

## Repository boundary

`app/pmt/repositories.py` defines the database-independent repository contract. `app/pmt/in_memory_repository.py` provides process-local storage and `app/pmt/services.py` contains application decisions. The future operational repository can implement the same contract without changing domain or route behavior.

## External limitations

No Azure SQL, SQLite, runtime Excel loading, Blob Storage, real attachment storage, live Enterprise reference lookup, Power BI, Snowflake, or production Entra configuration is implemented.

# API Contract

Base path: `/api/v1`. Responses are JSON except `204 No Content`. Browser API calls send `X-Development-Role: User|PMT Member|Admin`; the backend enforces the role. The header is accepted only in Development. `If-Match: "<version>"` is required for update, delete, lifecycle, and priority actions. Activity responses include `version` and an `ETag`.

Expected errors use RFC 9457 Problem Details fields: `type`, `title`, `status`, `detail`, `instance`, `correlationId`, and optional field-keyed `errors`. Common statuses: 400 invalid input, 403 role/read-only denial, 404 missing resource, 409 business/concurrency conflict, 428 missing version, 503 development authentication disabled.

## Maintenance Activities

| Method and path                                                  | Purpose / roles                                            | Request and response                                                                                                                                                                        | Validation, filters, concurrency                                                                                                                                                                               |
| ---------------------------------------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- | --------- | -------- | ----------------------------- | ---------------------------------------------------- |
| `GET /maintenance-activities`                                    | List; all development roles                                | Returns `{items,total,page,pageSize}`                                                                                                                                                       | `search`, `lifecycle`, `function`, `activityStatus`, `priority`, `source`, `legacy=true                                                                                                                        | false`, `page`, `pageSize`(1-200),`sort=id                         | title                                                                                          | lifecycle | priority | updatedAtUtc`, `direction=asc | desc`. Defaults page 1, 50 rows, updated descending. |
| `POST /maintenance-activities`                                   | Create; User, PMT Member, Admin                            | JSON activity payload; returns created activity, 201 and ETag                                                                                                                               | Requires unique ID, title, valid purpose hierarchy, IL1 mandatory attributes, exactly one responsible PMT, and valid reference values. No optimistic token for creation. Missing priority defaults to Backlog. |
| `GET /maintenance-activities/{id}`                               | Read; all development roles                                | Returns activity and ETag                                                                                                                                                                   | 404 if missing/deleted.                                                                                                                                                                                        |
| `PATCH /maintenance-activities/{id}`                             | Edit; PMT Member, Admin                                    | JSON patch of editable attributes; returns updated activity and ETag                                                                                                                        | `If-Match` required. Legacy-origin rows are mutable in Demo mode and read-only outside Demo; priority/lifecycle use dedicated actions. 409 on stale version.                                                   |
| `DELETE /maintenance-activities/{id}`                            | Delete; Admin                                              | Empty response, 204                                                                                                                                                                         | `If-Match` required. Only rejected activities; soft delete affects the active session DB. Baseline is never changed.                                                                                           |
| `POST /maintenance-activities/{id}/lifecycle-transitions`        | Mature; PMT Member/Admin                                   | `{"targetLifecycle":"IL2"}`; returns updated activity and ETag                                                                                                                              | `If-Match` required. Only one next stage, cumulative phase requirements validated. IL2→IL3 is Admin-only and requires Prioritized. Legacy-origin rows are mutable in Demo mode.                                |
| `POST /maintenance-activities/{id}/priority-decisions`           | Prioritize/reject/retain backlog; Admin                    | `{"decision":"Prioritized                                                                                                                                                                   | Rejected                                                                                                                                                                                                       | Backlog","comment":"optional"}`; returns updated activity and ETag | `If-Match` required; only IL2 activities; Prioritized validates cumulative IL2 mandatory data. |
| `GET /maintenance-activities/{id}/history`                       | Read lifecycle and decision history; all development roles | `{lifecycle:[...],priority:[...]}`                                                                                                                                                          | 404 for missing/deleted activity.                                                                                                                                                                              |
| `GET /maintenance-activities/{id}/attachments`                   | Read metadata; all development roles                       | Array of attachment metadata                                                                                                                                                                | No file content is stored.                                                                                                                                                                                     |
| `POST /maintenance-activities/{id}/attachments`                  | Add metadata; PMT Member/Admin                             | `If-Match` required; `{"metadata":{"fileName":"case.pdf","contentType":"application/pdf","fileReference":"...","isBusinessCase":true}}`; returns metadata, updated parent version, and ETag | Filename required; parent version increments transactionally; legacy-origin mutability follows Demo policy; no file upload/storage.                                                                            |
| `DELETE /maintenance-activities/{id}/attachments/{attachmentId}` | Remove metadata; PMT Member/Admin                          | `If-Match` required; empty response, 204 with updated ETag                                                                                                                                  | Parent version increments transactionally; stale writes return 409. Metadata only.                                                                                                                             |

Example create payload:

```json
{
  "id": "MA-123",
  "title": "Reduce component variation",
  "description": "Consolidate two equivalent parts.",
  "complexity": "Simple",
  "purpose1": "Cost-out",
  "purpose2": "Technical",
  "function": "PD",
  "scope": "PN-1001, PN-1002",
  "pctm": 5,
  "revenue": 0,
  "capex": 0,
  "opex": 0,
  "capexOwner": "IND",
  "initiator": "Development user",
  "functions": ["PD"],
  "divisions": ["DBS"],
  "pmts": ["PMT A"],
  "productLines": ["Line A"],
  "requestedDate": "2027-01-01",
  "plannedCompletion": "2027-06-01"
}
```

## Reference Data

All are `GET`, available to development roles, and return arrays. `/reference-data/purposes` returns `{level1,level2}` rows; `/lifecycle-stages` returns `{id,name}` rows. Other endpoints: `/functions`, `/complexities`, `/capex-owners`, `/priority-statuses`, `/activity-statuses`, `/pmts`. The PMT endpoint currently returns an empty list because there is no approved reference source in the prototype.

## Imports And Migration

| Method and path                  | Purpose / roles                                   | Request and response                              | Validation and errors                                                                              |
| -------------------------------- | ------------------------------------------------- | ------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| `GET /imports/{importId}`        | Import status/audit; all development roles        | Counts and row-level results/errors               | 404 unknown import.                                                                                |
| `POST /migrations/local-storage` | Explicit browser migration; all development roles | `{"records":[...]}`; summary and per-row outcomes | Exact existing local copy skipped; same-ID differing data fails; no overwrite or browser deletion. |
| `GET /migrations/{migrationId}`  | Migration status; all development roles           | Stored summary and rows                           | 404 unknown migration UUID.                                                                        |

The localStorage client presents a preview and offers an independent JSON backup download.
Excel import is not a Demo runtime API operation. Build/rebuild the immutable baseline with `py -3.12 scripts/build_demo_baseline.py --source <workbook>`; fresh demo sessions use only the baseline/session SQLite databases.

## Health And Runtime Configuration

- `GET /health`: process health.
- `GET /ready`: SQLite integrity, foreign-key check, and migration count.
- `GET /runtime-config.js`: public non-secret `API_BASE_URL` assignment for the frontend.
- `GET /api/v1/demo-session`: Demo-only, non-sensitive session ID, start time, baseline timestamp/count, current activity count, and reset-on-next-start flag.
- `GET /`: redirects to the current application HTML. `GET /index.html` redirects through a static meta refresh.
- `GET /pmt_activity_management_white_logo_dark_mode.html`, `/src/{allowed frontend files}`, and `/UI_DEV/{allowed assets}`: local static host; backend, workbook, database and other project paths are denied.
- `OPTIONS` on the API host: CORS preflight response for the documented local origins and request headers.

Example validation problem:

```json
{
  "type": "https://example.invalid/problems/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "detail": "Complete the mandatory information before prioritization.",
  "instance": "/api/v1/maintenance-activities/MA-123/priority-decisions",
  "correlationId": "...",
  "errors": { "plannedStart": ["plannedStart is required for IL2."] }
}
```

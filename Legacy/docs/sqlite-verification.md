# SQLite Verification

## Open The Databases

1. Build the baseline explicitly with `py -3.12 scripts/build_demo_baseline.py --source "SAM_Export_04272026022750_deduplicated.xlsx"`.
2. Record `data/baseline/baseline-manifest.json` and the baseline hash. Open `data/baseline/pmt-demo-baseline.db` for read-only inspection; do not edit it.
3. Start `py -3.12 scripts/start_demo.py`, then stop the backend before opening `data/session/pmt-demo-session.db` in the VS Code SQLite extension.
4. Run the queries below against each DB as indicated. Never edit either DB directly; modify session data through the API/UI. A fresh demo start replaces the session DB from baseline.

## Verification Queries

```sql
SELECT COUNT(*) FROM MaintenanceActivities; -- run on baseline and session

SELECT COUNT(*) AS ActiveCount
FROM MaintenanceActivities
WHERE IsDeleted = 0;

SELECT Lifecycle, COUNT(*) AS Count
FROM MaintenanceActivities
GROUP BY Lifecycle
ORDER BY Lifecycle;

SELECT PrioritizationStatus, COUNT(*) AS Count
FROM MaintenanceActivities
GROUP BY PrioritizationStatus;

SELECT Id, Title, Lifecycle, PrioritizationStatus, Version
FROM MaintenanceActivities
ORDER BY UpdatedAtUtc DESC
LIMIT 20;

SELECT *
FROM MaintenanceActivityLifecycleHistory
WHERE MaintenanceActivityId = 'MA-EXAMPLE'
ORDER BY ChangedAtUtc;

SELECT *
FROM MaintenanceActivityPriorityHistory
WHERE MaintenanceActivityId = 'MA-EXAMPLE'
ORDER BY DecidedAtUtc;

SELECT MaintenanceActivityId, ProductNumber
FROM MaintenanceActivityProductNumbers
ORDER BY MaintenanceActivityId, ProductNumber;

PRAGMA foreign_key_check;
PRAGMA integrity_check;
```

Baseline and a fresh session should begin with the same canonical activity count. The baseline manifest’s SHA-256 must match `Get-FileHash data/baseline/pmt-demo-baseline.db -Algorithm SHA256`. Session operations may change `Version`, source-session history, and `IsDeleted`; the baseline hash must remain byte-for-byte unchanged. `foreign_key_check` returns no rows and `integrity_check` returns `ok`. A session soft delete leaves `IsDeleted=1`; the activity is restored after the next fresh start.

To compare counts before/after a new session, stop the API, run `py -3.12 scripts/start_demo.py`, then inspect the session DB again. `resume_demo.py` must retain the existing session changes.

## Manual Acceptance Checklist

A. **Create MA**: create a fully valid activity in the UI as User; refresh; confirm it remains and inspect the session `MaintenanceActivities`, normalized related tables, source `Local`, version 1.

B. **Edit**: switch to PMT Member; edit a local MA; save; confirm `Version` increments and `UpdatedAtUtc` changes.

C. **Lifecycle**: as PMT Member, advance IL1 to IL2; inspect lifecycle history. Attempt IL2 to IL3 as PMT Member and confirm 403. As Admin, prioritize after IL2 mandatory data is present; confirm the priority history row and that lifecycle stays IL2. As Admin, promote it to IL3; confirm lifecycle history.

D. **Rejection/deletion**: as Admin reject a local IL2 MA; filter Prioritization by Rejected; delete it; confirm `IsDeleted=1` and that the API no longer lists it. Attempt deletion before rejection and confirm conflict.

E. **Seeded legacy MA**: in Demo mode, edit/enrich a baseline-origin MA as PMT Member; confirm its `Source=LegacyExcel` marker remains informational. Mature it, prioritize/reject as Admin, and delete only in the session. Restart fresh and confirm baseline values/lifecycle/priority/deleted rows are restored.

F. **Concurrency**: open one MA in two tabs; save a change in tab A; submit the stale version from tab B; confirm 409 and a reload/cancel prompt, never a silent overwrite.

G. **Permissions**: select User and attempt a protected endpoint; confirm 403. Attempt lifecycle maturation as User; confirm 403. The development header is not a production identity.

H. **Session reset/resume**: edit a seeded MA and create a new MA. Refresh and open a second tab; both see the changes. Stop backend, run `resume_demo.py`, and confirm changes remain. Stop it and run `start_demo.py`; the edited MA returns to baseline, deleted MAs return, and new IDs are absent. Compare baseline SHA-256 before/after.

Automated suite: `py -3.12 -m unittest discover -s backend/tests -v`.

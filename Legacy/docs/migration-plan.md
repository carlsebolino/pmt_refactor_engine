# Migration Plan

## Excel To Immutable Baseline

Excel is used only by the explicit baseline-build command. The source path is required:

```powershell
py -3.12 scripts/build_demo_baseline.py --source "SAM_Export_04272026022750_deduplicated.xlsx"
```

The command builds a temporary SQLite database, applies migrations, reads the first worksheet with normalized headers, maps known fields, keeps row-level import audit (including unknown source columns), validates counts/foreign keys/integrity, and atomically replaces `data/baseline/pmt-demo-baseline.db` only after successful validation. It writes `data/baseline/baseline-manifest.json` with source and baseline SHA-256, row/import counts, canonicalization policy, schema version, and UTC generation time. The source hash is checked before and after import; Excel is never modified. The first occurrence per legacy ID remains the operational seed row; later rows are skipped but retained in audit. This policy is provisional and needs business confirmation because duplicate rows can differ.

The baseline preserves `Source=LegacyExcel` and `IsLegacy=1` for traceability. Non-current classification/function labels are imported with row warnings and preserved unchanged.

## Baseline To Demo Session

`py -3.12 scripts/start_demo.py` takes the process lock, refuses to start if a server is already listening, verifies the baseline hash/read-only/integrity/count, deletes any previous disposable session DB, copies the baseline to `data/session/pmt-demo-session.db`, verifies the copy, writes the session manifest, and starts the backend against the session path. Demo operations never read Excel or connect to baseline for writes. Stopping the backend leaves the session DB available for inspection; the next fresh start resets it. `py -3.12 scripts/resume_demo.py` explicitly reopens the prior session without resetting it.

During Demo mode, LegacyExcel provenance is informational: ordinary role, lifecycle, validation, and concurrency rules apply to imported records exactly as to new records. Session deletion is soft; the baseline copy remains unchanged, and the deleted record returns after the next fresh start.

## Browser localStorage To Demo Session

1. In Activity Portfolio, choose **Review localStorage migration**. The browser shows count, missing mandatory values, and repeated IDs.
2. Export a JSON backup before migrating if desired.
3. Choose **Import reviewed records**. The browser sends the collection to the migration endpoint in the current session.
4. Exact existing copies skip; same-ID differing data fails without overwrite.
5. Browser `pmtLocal` remains untouched. Clearing it requires the separate confirmed action.

## Demo SQLite To Future Azure SQL

Keep the API/domain/service contracts stable. Replace the repository behind `ActivityRepository` after operational data ownership, identity, network, backup, migration, and retention decisions are approved. Do not copy session changes into the baseline. See [azure-readiness.md](azure-readiness.md).

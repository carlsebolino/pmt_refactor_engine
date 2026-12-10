# PMT Activity Management

The existing vanilla HTML experience uses a local Python HTTP/JSON API backed by SQLite. The browser never opens SQLite; the API owns operational reads and writes. Excel is only read by the explicit baseline-build command, never during Demo startup or normal operation.

## Prerequisites

- Windows with Python 3.12 (`py -3.12 --version`).
- No pip packages, Node.js, .NET SDK, or globally installed dependencies are required. The API, SQLite driver, migration runner, test runner, and workbook ZIP/XML reader use the Python standard library.

## Baseline And Demo Sessions

Excel is used only to build or rebuild the immutable seed baseline. Normal demo startup uses SQLite and does not need the workbook to be present:

```powershell
py -3.12 scripts/build_demo_baseline.py --source "SAM_Export_04272026022750_deduplicated.xlsx"
```

The build validates the workbook import, database integrity, source hash, and row counts before atomically replacing `data/baseline/pmt-demo-baseline.db`. It writes `data/baseline/baseline-manifest.json`; it never modifies the workbook. The first-occurrence duplicate policy is provisional and included in that manifest.

If the existing baseline is already verified against the same workbook, the command reuses it without changing the immutable file. Add `--force` only when an intentional rebuild is needed, such as after changing import rules. Stop the demo server first. Windows/OneDrive may deny replacing an existing baseline; if so, the old baseline remains unchanged and read-only.

Start a fresh demonstration from the project root:

```powershell
py -3.12 scripts/start_demo.py
```

Open <http://localhost:5000/>. This command always recreates `data/session/pmt-demo-session.db` from the baseline. **All demo changes are temporary and are discarded the next time this command is run.** Browser refreshes and additional tabs retain the current session’s changes.

To reopen the existing session without resetting it:

```powershell
py -3.12 scripts/resume_demo.py
```

`py -3.12 -m backend.server` is not a demo start command; the backend refuses direct startup without the session lock and metadata. Demo roles are enabled through the local role switcher and are not production authentication.

## Verify And Test

```powershell
py -3.12 -m unittest discover -s backend/tests -v
```

See [docs/sqlite-verification.md](docs/sqlite-verification.md) for VS Code SQLite extension steps, read-only baseline inspection, session inspection, SQL checks, reset verification, and the manual acceptance checklist. The session DB is at `data/session/pmt-demo-session.db`; it may be inspected while stopped and is replaced on the next fresh demo start.

To migrate the old browser `pmtLocal` data, use the explicit preview/backup/migration workflow in Activity Portfolio. It does not merge conflicting IDs or clear localStorage automatically.

## Project Map

- `pmt_activity_management_white_logo_dark_mode.html`: preserved UI, styles, and view composition.
- `src/`: runtime config, API client, application services, browser-only session state, and explicit localStorage migration adapter.
- `backend/`: domain validation, HTTP routes, application/import services, repository Protocol, SQLite repository, versioned SQL migrations, and integration tests.
- `data/baseline/`: immutable accepted seed DB and hash manifest.
- `data/session/`: disposable working DB and session manifest; reset on the next fresh start.
- `docs/`: architecture, API, model, migration, authentication, and Azure-readiness decisions.
- `UI_DEV/`: existing Grundfos assets; relative paths remain unchanged.
- `archive/`: historical workbooks, development database, superseded documentation, and font specimens. These are not used by the demo.

See [docs/architecture.md](docs/architecture.md) and [docs/api-contract.md](docs/api-contract.md) for boundaries and endpoint behavior.
The historical before/after inventory is in [archive/docs/current-functionality-inventory.md](archive/docs/current-functionality-inventory.md).

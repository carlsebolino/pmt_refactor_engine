# Demo SQLite Data

- `baseline/pmt-demo-baseline.db` is the accepted seed and is opened read-only after construction. Its manifest records source and baseline hashes.
- `session/pmt-demo-session.db` is the active writable database used by the Demo API. A fresh start replaces it from baseline; resume mode retains it. Session files/manifests are ignored by Git.

Build the baseline with `py -3.12 scripts/build_demo_baseline.py --source "path/to/source.xlsx"`. Start fresh with `py -3.12 scripts/start_demo.py`, or resume with `py -3.12 scripts/resume_demo.py`. Never edit either DB directly; use the API and numbered migrations.

VS Code SQLite inspection steps, verification queries and reset checks are in [../docs/sqlite-verification.md](../docs/sqlite-verification.md).

---
description: "Continue PMT implementation safely from the repository handover context"
name: "PMT Continuation Handover"
argument-hint: "Describe the next PMT subtask or continuation priority"
agent: "agent"
---

Continue the Product Maintenance Tool rebuild in the active GF_PMTT repository.

## Handover source

Before editing, read and apply:

1. `PMT_IMPLEMENTATION_CONTEXT.md`
2. `AGENTS.md`
3. `.github/copilot-instructions.md`
4. `docs/project-files.md`
5. The maintained document matching the requested subtask, especially:
   - `docs/architecture.md`
   - `docs/error-handling.md`
   - `docs/style-guide.md`
   - `docs/development.md`
   - `docs/pmt.md`

Do not treat `Legacy/` or `Grundfos_Design_Manual/` as maintained implementation folders. Inspect them only as read-only evidence.

## Starting task

${input:nextPmtSubtask:Describe the next PMT subtask to implement}

If the requested subtask is ambiguous or conflicts with repository instructions, inspect the current implementation before asking a concise blocking question.

## Current implementation state

The app already contains:

- Flask application-factory and `app/pmt` blueprint architecture.
- Maintenance Activity domain, service, repository contract, in-memory repository, and deterministic fixtures.
- User, PMT Member, and Admin Development roles.
- Create, edit, portfolio, detail, maturity, prioritization, comparison, rejection/deletion, and dashboard routes.
- Lifecycle stages IL1.1, IL1.2, IL1.3, IL2, IL3, IL4, and IL5.
- Legacy seed-style records marked read-only.
- Browser localStorage persistence for local activities, prototype analysis requests, and theme preference.
- Grundfos TheSans assets and the Legacy-inspired sidebar/topbar application shell.
- Shared HTML/JSON error handling and existing Vite/Azure structure.

The next known priorities are:

1. Complete live browser workflow verification.
2. Confirm workbook-specific field and lifecycle requirements if authoritative workbook files become available.
3. Improve extended financial overview duplicate-ID warnings and excluded-record reporting.
4. Replace temporary local-server/browser persistence only after an approved operational database and repository decision.

## Protect existing work

Before editing:

- Run `git status --short --branch`.
- Preserve unrelated modified and untracked files.
- Do not overwrite, revert, format, stage, move, or delete unrelated changes.
- Do not edit `Legacy/` or `Grundfos_Design_Manual/` originals.
- Do not edit generated `app/static/dist`, `node_modules`, `.venv`, or cache folders.

## Implementation rules

- Preserve the Flask application factory and `main:app` entry point.
- Keep route handlers thin; put reusable decisions in domain/services/repositories.
- Keep the repository interface database-independent.
- Do not introduce SQLite or runtime Excel loading.
- Do not add an operational production database until the target database, identity, networking, driver, ORM, and migration approach are confirmed.
- Do not silently promote an IL2 activity. Prioritization is a separate decision.
- Complex activities require PMT Member/Admin planning rules and Admin prioritization before IL2-to-IL3 promotion.
- Legacy/read-only activities must remain unable to edit, mature, prioritize, or delete.
- Use full “Maintenance Activity” terminology rather than “MA” in user-facing text.
- Preserve the existing shared error envelope and abort with safe HTTP descriptions.
- Preserve approved colors, fonts, logos, icons, light/dark contrast, keyboard access, and responsive layout.

## Work method

1. Inspect the current files relevant to the requested subtask.
2. Identify defects or gaps against the handover context and the user's requested behavior.
3. Implement the smallest coherent change.
4. Add or update pytest coverage for behavior changes.
5. Update maintained documentation and `docs/project-files.md` when maintained files or behavior change.
6. Update `PMT_IMPLEMENTATION_CONTEXT.md` with the actual result, decisions, tests, remaining work, and dated work log.
7. Do not stop after planning or scaffolding. Implement, test, document, and leave the app runnable.

## Verification

Run the checks appropriate to the changed files, then the complete applicable checks:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m djlint app/templates --check
.\.venv\Scripts\python.exe -m djlint app/templates --lint
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
npm run check
```

Report actual executed results. Do not claim a check passed unless it ran successfully.

## Required handover update

Before completion, update `PMT_IMPLEMENTATION_CONTEXT.md` so it accurately records:

- implemented status;
- relevant routes, services, repositories, templates, and tests;
- actual functional parity result;
- known gaps and deferred dependencies;
- changed files;
- test results;
- remaining work;
- next recommended subtask.

Finish by reporting:

- what changed;
- files created or modified;
- tests executed and actual results;
- live browser verification performed, if any;
- unresolved decisions;
- pre-existing working-tree changes left untouched;
- the exact next subtask recommended for continuation.

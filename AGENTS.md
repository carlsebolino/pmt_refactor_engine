# Instructions for AI coding agents

This file is the starting point for AI agents working in this repository. The application is a
beginner-friendly Flask starter that follows the application-factory and blueprint structure used
in Miguel Grinberg's Flask examples.

This file complements rather than replaces `.github/copilot-instructions.md`. `AGENTS.md` provides
agent-oriented workflow and routing instructions, while GitHub's repository-wide Copilot file is
used by Copilot surfaces that do not consistently support agent instructions, including Copilot
code review. Keep both files aligned and avoid conflicting rules.

## Read before changing anything

1. Read `docs/project-files.md` to understand what each maintained file owns.
2. Read the document that matches the task:
   - application structure: `docs/architecture.md`
   - HTML and JSON error handling: `docs/error-handling.md`
   - optional Entra ID and Snowflake OAuth: `docs/optional-entra-snowflake.md`
   - local setup: `docs/local-development-setup.md`
   - quality and tools: `docs/development.md`
   - interface work: `docs/style-guide.md`
   - deployment and branch policy: `docs/azure-devops.md`
3. Read `.github/copilot-instructions.md` for repository-wide implementation rules.
4. Inspect the working tree before editing. Preserve unrelated user changes.

## Put changes in the right place

| Change requested                        | Primary location                                      |
| --------------------------------------- | ----------------------------------------------------- |
| Flask startup or blueprint registration | `app/__init__.py`                                     |
| Environment-backed setting              | `config.py` and `.env.example`                        |
| Page route or health endpoint           | `app/<feature>/routes.py`                             |
| Shared error behavior                   | `app/errors/`                                         |
| Page structure and content              | `app/templates/`                                      |
| Browser behavior                        | `frontend/src/main.js`                                |
| Bootstrap theme and visual styling      | `frontend/src/styles/main.scss`                       |
| Python behavior tests                   | `tests/`                                              |
| Local developer automation              | `.vscode/` or `scripts/`                              |
| Azure build and deployment              | `azure-pipelines.yml` and `docs/azure-devops.md`      |
| Optional identity and Snowflake access  | `app/plugins/` and `docs/optional-entra-snowflake.md` |
| HTML pages or JSON API errors           | `app/errors/` and `docs/error-handling.md`            |

Do not edit `app/static/dist`, `node_modules`, `.venv`, cache folders, or `.coverage`. They are
generated locally.

## Architecture guardrails

- Construct Flask only through `app.create_app()`.
- Keep `main.py` as the thin `main:app` WSGI entry point.
- Group product areas into blueprints under `app/<feature>/` and register them in the factory.
- Load environment variables only through root `config.py`; never commit `.env` or other secrets.
- Keep route handlers small. Put reusable decisions in services and external integrations in
  adapters when those layers become necessary.
- Let `app/errors/` own application-wide failures. Mark JSON routes with `json_errors`, use `abort`
  with a safe description for expected HTTP failures, preserve the original status and headers, and
  never expose exception text or tracebacks in HTML or JSON responses.
- Keep optional integrations disabled by default. Entra tokens belong in the replaceable
  server-side user store, never in the Flask client-side session or logs. Production Entra startup
  must require a shared store factory; the in-memory implementation is local-only. Snowflake OAuth
  must use the authenticated user's validated token and parameterized queries.
- Protect a page or endpoint with `app.plugins.entra_auth.access.permission_required`. Permission
  checks must remain a separate explicit feature flag and resolve inherited roles through the shared
  access-control service. Decorated routes fail closed when checks are disabled; only a genuinely
  public route may use the explicit `allow_when_disabled=True` fallback. JSON callers receive 401
  instead of an HTML sign-in redirect. Add tests for anonymous, allowed, and denied paths whenever a
  route's required permissions change.
- Keep logout as a CSRF-protected POST and keep post-login redirects on safe local paths.
- Keep the single-artifact Azure model, and never swap production until staging's recorded Git tree
  exactly matches the reviewed `main` tree.
- Edit source assets under `frontend/src`; Vite owns the generated production assets.
- Follow `docs/style-guide.md`. Do not add decorative accent borders or proprietary font files.

## Verification

Run checks that match the change, then run the complete local quality task before completion:

```powershell
python -m ruff check .
python -m ruff format --check .
python -m djlint app/templates --check
python -m djlint app/templates --lint
python -m pytest --cov=app --cov-report=term-missing
npm run check
```

Use `python -m ...` from the activated `.venv`, or call `.\.venv\Scripts\python.exe -m ...` when the
environment is not activated.

## Documentation is part of the change

Every implementation, configuration, workflow, deployment, file-structure, or visual change must
update the relevant README or file under `docs/` in the same change. When files are added, moved, or
removed, update `docs/project-files.md`. Never postpone documentation to a later task.

## PMT implementation context

Before changing PMT functionality, read `PMT_IMPLEMENTATION_CONTEXT.md` and keep it accurate when behavior,
architecture, fields, contracts, routes, or tests change.

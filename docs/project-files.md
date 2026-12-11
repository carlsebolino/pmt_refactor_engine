# Project files in plain language

> **For:** non-technical project owners, new developers, reviewers, and AI coding agents.
>
> **Purpose:** explain what the maintained files do, where a change belongs, and which local files
> should never be edited or shared.

You do not need to understand every file to use the application. Start with the task table, then use
the detailed reference only when you need it.

## Find the right file by task

| I want to…                               | Start with                                                |
| ---------------------------------------- | --------------------------------------------------------- |
| Run the project for the first time       | `docs/local-development-setup.md` and `scripts/setup.ps1` |
| Change text or page structure            | `app/templates/`                                          |
| Change colors, spacing, fonts, or themes | `frontend/src/styles/main.scss` and `docs/style-guide.md` |
| Add small browser behavior               | `frontend/src/main.js`                                    |
| Add a page or API endpoint               | `app/<feature>/routes.py` and `docs/architecture.md`      |
| Change HTML or JSON error behavior       | `app/errors/` and `docs/error-handling.md`                |
| Add an environment setting               | `config.py` and `.env.example`                            |
| Enable Entra ID or Snowflake OAuth       | `app/plugins/` and `docs/optional-entra-snowflake.md`     |
| Add or update tests                      | `tests/`                                                  |
| Change local developer commands          | `.vscode/tasks.json` or `scripts/setup.ps1`               |
| Change deployment behavior               | `azure-pipelines.yml` and `docs/azure-devops.md`          |
| Guide an AI coding agent                 | `AGENTS.md` and `.github/copilot-instructions.md`         |

## Root files

These files sit at the top of the repository and control the whole project.

| File                   | Plain-language purpose                                                                                                                | Change it when…                                                                |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `README.md`            | Front door to the repository: what it is, how to run it, and where to read next.                                                      | The project summary, primary commands, or documentation links change.          |
| `AGENTS.md`            | Starting instructions for AI coding agents.                                                                                           | Architecture, routing, verification, or documentation rules change.            |
| `main.py`              | Creates the Flask application exposed as `main:app` for Flask and Gunicorn.                                                           | Usually never; application setup belongs in `app/__init__.py`.                 |
| `config.py`            | Loads `.env` and operating-system environment values into Flask configuration.                                                        | A new setting is introduced or validation rules change.                        |
| `azure-pipelines.yml`  | Defines pull-request checks, one dev artifact, staging revision markers, exact-tree verification, approval, and production slot swap. | The Azure build or release process changes. Update `docs/azure-devops.md` too. |
| `requirements.txt`     | Exact Python packages needed while the deployed app runs.                                                                             | A runtime Python dependency is added, removed, or upgraded.                    |
| `requirements-dev.txt` | Runtime packages plus tools used for tests, formatting, linting, and audits.                                                          | A Python development tool changes.                                             |
| `package.json`         | Frontend packages and the `npm run dev`, `build`, `format`, `lint`, and `check` commands.                                             | A frontend dependency or npm command changes.                                  |
| `package-lock.json`    | Exact resolved frontend dependency versions for repeatable installs.                                                                  | npm updates it after an intentional package change; do not hand-edit it.       |
| `pyproject.toml`       | Shared Ruff, pytest, coverage, and djLint rules.                                                                                      | Python or Jinja quality rules change.                                          |
| `vite.config.js`       | Tells Vite where source files live, which ports to use, and where to build assets.                                                    | Frontend entry points, development server behavior, or build output changes.   |
| `eslint.config.js`     | JavaScript linting rules and ignored generated folders.                                                                               | JavaScript quality rules change.                                               |
| `stylelint.config.js`  | SCSS/CSS linting rules.                                                                                                               | Stylesheet quality rules change.                                               |
| `.prettierrc.json`     | Formatting rules for JavaScript, SCSS, JSON, Markdown, and YAML.                                                                      | The team's frontend/document formatting style changes.                         |
| `.prettierignore`      | Files Prettier must not format, including Jinja templates handled by djLint.                                                          | A generated folder or separately formatted file type is introduced.            |
| `.editorconfig`        | Basic whitespace and line-ending rules shared by editors.                                                                             | Repository-wide indentation or line-ending policy changes.                     |
| `.gitattributes`       | Makes Git check out detected text files with LF line endings, including on Windows.                                                   | Repository-wide Git line-ending policy changes.                                |
| `.gitignore`           | Local, generated, private, and cache files Git must not commit.                                                                       | A new generated or private file is introduced.                                 |
| `.python-version`      | Records the shared Python major/minor version.                                                                                        | The project deliberately upgrades Python.                                      |
| `.nvmrc`               | Records the shared Node.js major version.                                                                                             | The project deliberately upgrades Node.js.                                     |
| `.flaskenv`            | Safe shared Flask CLI defaults; currently selects local port `5001`.                                                                  | A non-secret Flask development default changes.                                |
| `.env.example`         | Safe list of environment-variable names and example development values.                                                               | `config.py` gains or removes a setting. Never place real secrets here.         |

## Flask application files

| File or folder                                      | Plain-language purpose                                                                                                                                       | Change it when…                                                                  |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------- |
| `app/__init__.py`                                   | Application factory. Creates Flask, loads configuration, registers blueprints, and connects Vite helpers.                                                    | A blueprint or Flask extension must be registered for the whole app.             |
| `app/vite.py`                                       | Connects Flask/Jinja to Vite's development server or built asset manifest.                                                                                   | The frontend build integration changes.                                          |
| `app/plugins/__init__.py`                           | Switchboard that initializes only the optional features enabled in configuration.                                                                            | An optional plugin is added or its dependency order changes.                     |
| `app/plugins/entra_auth/__init__.py`                | Wires Authlib, Flask-Login, the user store, role service, and auth routes into Flask.                                                                        | Entra plugin startup or extension registration changes.                          |
| `app/plugins/entra_auth/access.py`                  | Provides fail-closed `@permission_required` checks for HTML pages and JSON API routes.                                                                       | Route permission behavior, fallback, or all/any matching changes.                |
| `app/plugins/entra_auth/models.py`                  | Defines user, role, permission, and OAuth token models attached to `current_user`.                                                                           | Identity or access data carried inside the application changes.                  |
| `app/plugins/entra_auth/routes.py`                  | Provides safe local login redirects, callback, CSRF-protected POST logout, and JSON identity routes.                                                         | The sign-in, sign-out, redirect, or safe identity response changes.              |
| `app/plugins/entra_auth/services.py`                | Resolves roles and permissions, validates tokens, and defines replaceable user storage.                                                                      | Role, permission, token, or server-side storage behavior changes.                |
| `app/plugins/snowflake_oauth/__init__.py`           | Registers and exposes the optional Snowflake client.                                                                                                         | Snowflake plugin startup or lookup changes.                                      |
| `app/plugins/snowflake_oauth/client.py`             | Connects with the current user's OAuth token and returns rows or scalar values.                                                                              | Snowflake connection or query-helper behavior changes.                           |
| `app/main/__init__.py`                              | Declares the `main` blueprint.                                                                                                                               | The blueprint name or URL prefix changes.                                        |
| `app/main/routes.py`                                | Owns the home page and `/health` endpoint.                                                                                                                   | These routes change; create a new sibling blueprint for a separate product area. |
| `app/errors/__init__.py`                            | Declares the shared error blueprint.                                                                                                                         | Shared error registration changes.                                               |
| `app/errors/handlers.py`                            | Preserves HTTP status/headers and renders safe HTML or structured JSON errors.                                                                               | Error payloads, templates, or status handling changes.                           |
| `app/errors/responses.py`                           | Marks JSON routes and decides whether the current error should be HTML or JSON.                                                                              | API detection, path prefixes, or content negotiation changes.                    |
| `app/templates/base.html`                           | Shared HTML shell containing metadata, header, navigation, theme control, assets, and footer.                                                                | A site-wide page element or approved font CDN link changes.                      |
| `app/templates/index.html`                          | Content of the application overview page.                                                                                                                    | The home page content or structure changes.                                      |
| `app/templates/errors/403.html`                     | Page shown when a signed-in user lacks a required permission.                                                                                                | The access-denied explanation changes.                                           |
| `app/templates/errors/404.html`                     | Page shown when a URL does not exist.                                                                                                                        | The not-found message changes.                                                   |
| `app/templates/errors/500.html`                     | Page shown after an unexpected server error.                                                                                                                 | The server-error message changes.                                                |
| `app/templates/errors/http_error.html`              | Generic friendly page for HTTP statuses without a tailored template.                                                                                         | The fallback error-page presentation changes.                                    |
| `app/static/dist/`                                  | Generated, fingerprinted CSS/JavaScript produced by Vite.                                                                                                    | Never edit it. Run `npm run build`; CI generates it for deployment.              |
| `app/static/fonts/`                                 | Approved Grundfos TheSans WOFF2 and TTF font files supplied by the design manual.                                                                            | Font assets change or approved licensing documentation changes.                  |
| `app/pmt/`                                          | PMT domain, maturity readiness, shared filtering, in-memory repository and temporary attachment storage, services, forms, permissions, fixtures, and routes. | PMT behavior or repository contracts change.                                     |
| `app/templates/pmt/`                                | PMT landing, forms, portfolio, detail, mature, prioritization, and comparison templates; no self-service analysis pages.                                     | PMT page structure or content changes.                                           |
| `app/templates/pmt/_activity_overlay.html`          | Server-rendered, scrollable activity detail fragment used by the portfolio dialog.                                                                           | Portfolio overlay content or activity attributes change.                         |
| `docs/pmt.md`                                       | PMT feature behavior, roles, routes, temporary data, and external limitations.                                                                               | PMT implementation or handover behavior changes.                                 |
| `PMT_IMPLEMENTATION_CONTEXT.md`                     | Shared implementation context and future developer backlog.                                                                                                  | PMT behavior, architecture, fields, tests, or contracts change.                  |
| `PMT - Activity Data points, -Phases & -Types.xlsx` | Read-only PMT field, lifecycle, and purpose reference; not loaded by the application.                                                                        | Business owners update the reference workbook separately.                        |

## Frontend source files

| File                            | Plain-language purpose                                                                           | Change it when…                                          |
| ------------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| `frontend/src/main.js`          | Browser entry point for themes, PMT forms, dashboard, and prototype browser storage.             | Small browser-side behavior changes.                     |
| `frontend/src/styles/main.scss` | Bootstrap customization, design tokens, font CDN insertion point, themes, and component styling. | The visual design changes. Follow `docs/style-guide.md`. |

## Tests and setup automation

| File                                   | Plain-language purpose                                                                       | Change it when…                                                    |
| -------------------------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `tests/conftest.py`                    | Creates isolated Flask test applications and browser-like test clients.                      | Tests need another shared fixture.                                 |
| `tests/test_main.py`                   | Verifies routes, errors, production secret safety, and Vite asset behavior.                  | Application behavior changes or a regression needs coverage.       |
| `tests/test_entra_auth_plugin.py`      | Verifies sign-in, safe redirects, CSRF logout, production storage, tokens, and roles.        | Entra identity, session, token, storage, or role behavior changes. |
| `tests/test_errors.py`                 | Verifies safe HTML/JSON errors, negotiation, headers, prefixes, and hidden 500 details.      | Shared error behavior or API detection changes.                    |
| `tests/test_permissions.py`            | Verifies fail-closed checks, JSON 401s, inherited access, matching, and friendly 403s.       | Permission configuration or decorator behavior changes.            |
| `tests/test_pipeline.py`               | Verifies production swap ordering and the exact staged Git-tree gate.                        | Artifact promotion or deployment safety behavior changes.          |
| `tests/test_snowflake_oauth_plugin.py` | Verifies optional startup, OAuth connection settings, results, and cleanup.                  | Snowflake client or plug-in behavior changes.                      |
| `scripts/setup.ps1`                    | One-command Windows setup: creates `.venv`, installs packages, and creates a private `.env`. | First-time setup steps or dependencies change.                     |

## VS Code and agent instructions

| File                                                  | Plain-language purpose                                                              | Change it when…                                                          |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| `.vscode/extensions.json`                             | Recommends the editor extensions used by the project.                               | A required editor tool changes.                                          |
| `.vscode/settings.json`                               | Selects formatters, Jinja language handling, Python environment, and save behavior. | Shared editor behavior changes.                                          |
| `.vscode/launch.json`                                 | Starts Flask under the VS Code debugger.                                            | Debug startup behavior changes.                                          |
| `.vscode/tasks.json`                                  | Provides beginner-friendly start, format, test, and quality tasks.                  | A common local command changes.                                          |
| `.github/copilot-instructions.md`                     | Repository-wide rules for GitHub Copilot surfaces, including code review.           | Architecture, styling, delivery, quality, or documentation rules change. |
| `AGENTS.md`                                           | Portable workflow and routing instructions for compatible AI coding agents.         | Agent routing or repository-wide guardrails change.                      |
| `.github/prompts/pmt-continuation-handover.prompt.md` | Workspace prompt for handing PMT continuation work to another agent.                | PMT handover scope or continuation priorities change.                    |

## Documentation files

| File                               | What it explains                                                                          |
| ---------------------------------- | ----------------------------------------------------------------------------------------- |
| `docs/README.md`                   | Documentation menu and recommended reading paths.                                         |
| `docs/local-development-setup.md`  | Step-by-step Windows setup for a first-time or non-technical user.                        |
| `docs/project-files.md`            | This file-by-file reference.                                                              |
| `docs/architecture.md`             | Why the app uses a factory and blueprints, and how to scale it.                           |
| `docs/error-handling.md`           | How page and API failures become safe, useful HTML or JSON responses.                     |
| `docs/optional-entra-snowflake.md` | How to enable, configure, use, secure, and troubleshoot the optional plugins.             |
| `docs/style-guide.md`              | Typography, CDN fonts, colors, borders, layout, themes, and accessibility.                |
| `docs/development.md`              | Formatter, linter, test, audit, VS Code, and definition-of-done rules.                    |
| `docs/azure-devops.md`             | Azure resources, branch policies, pull-request checks, staging, and production promotion. |

## Local, generated, or private files

These items may appear after setup or testing. They are not maintained source files.

| Path                       | What created it                  | What to do with it                                                      |
| -------------------------- | -------------------------------- | ----------------------------------------------------------------------- |
| `.env`                     | Setup script or a developer      | Keep private. Never commit, paste into chat, or include in screenshots. |
| `.venv/`                   | Python virtual-environment setup | Leave it local. Recreate it instead of editing files inside it.         |
| `node_modules/`            | `npm install`                    | Leave it local. Recreate it from `package-lock.json`.                   |
| `app/static/dist/`         | `npm run build`                  | Do not hand-edit or commit it; rebuild it.                              |
| `.coverage`                | `pytest --cov=app`               | Safe to delete. It is recreated during the next coverage run.           |
| `htmlcov/`                 | An optional HTML coverage report | Open locally if useful; do not commit it.                               |
| `__pycache__/` and `*.pyc` | Python                           | Ignore them; Python recreates them.                                     |
| `.pytest_cache/`           | pytest                           | Ignore it; pytest recreates it.                                         |
| `.ruff_cache/`             | Ruff                             | Ignore it; Ruff recreates it.                                           |
| `logs/`                    | Application or developer tools   | Keep local and check for sensitive data before sharing.                 |

## Rules for humans and agents

1. Edit source files, never generated output.
2. Keep secrets in `.env` or Azure App Service settings, never in Git or documentation.
3. Preserve unrelated working-tree changes.
4. Add or update tests for behavior changes.
5. Run the quality checks in `docs/development.md`.
6. Update the relevant documentation in the same change.
7. Update this file whenever the maintained file structure changes.

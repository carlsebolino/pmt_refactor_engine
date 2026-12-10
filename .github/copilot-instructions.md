# GitHub Copilot instructions

This repository is a beginner-friendly Flask application that follows Miguel Grinberg's
application-factory and blueprint organization. Preserve that architecture in every suggestion.
Read `AGENTS.md` and `docs/project-files.md` before changing unfamiliar parts of the repository.
This file intentionally remains alongside `AGENTS.md` because some GitHub Copilot features use the
repository-wide instructions here without supporting agent instruction files.

## Architecture rules

- Create the Flask app only in `app.create_app`; never introduce a module-level app inside a
  blueprint.
- Keep `main.py` as the thin WSGI entry point exposing `main:app`. Use
  `flask --debug --app main:app run` for development and Gunicorn for Azure App Service.
- Keep local Flask on port 5001 through the committed `.flaskenv`; port 5000 is reserved on some
  Windows development machines. Do not change Azure's Gunicorn port 8000 or Vite's port 5173.
- Put each product area in `app/<feature>/` with a Blueprint declared in `__init__.py`, routes in
  `routes.py`, and feature-specific forms, models, or services in separate modules.
- Register every blueprint in `app/__init__.py`. Use `url_for("blueprint.endpoint")` in templates.
- Read configuration from environment variables in root `config.py`. Add a safe example to
  `.env.example`, never commit secrets, and never call `load_dotenv` from feature modules.
- Keep route handlers thin. Move reusable business logic into service modules and external-system
  code into adapters.
- Add or update pytest coverage for behavior changes. Tests must use the application factory.
- Keep application-wide error formatting in `app/errors/`. Use `@json_errors` for JSON routes outside
  configured API prefixes, raise expected failures with `abort`, preserve HTTP status and headers,
  and never serialize internal exceptions or tracebacks to clients. Follow `docs/error-handling.md`.
- Keep optional features under `app/plugins/` and disabled by default. For the included Entra and
  Snowflake plugins, read `docs/optional-entra-snowflake.md` before changing identity, role, token,
  user-store, or query behavior.
- Never serialize or log OAuth access tokens, refresh tokens, or client secrets. Keep tokens on the
  server-side user model, validate expiry before Snowflake use, and pass SQL values as parameters.
  Require a shared user-store factory whenever Entra runs in production.
- Use `permission_required` for optional route authorization. A decorated route must fail closed
  while enforcement is disabled unless a genuinely public fallback explicitly sets
  `allow_when_disabled=True`. Require Entra when checks are enabled, derive permissions from direct
  and inherited roles, return JSON 401 errors to API callers, and test anonymous, allowed, and denied
  behavior for protected routes.
- Keep logout as a CSRF-protected POST. Accept post-login destinations only when they are safe local
  application paths.

## Frontend rules

- Keep source assets in `frontend/src`; never edit generated files in `app/static/dist`.
- Import the frontend entry from `frontend/src/main.js`; let Vite fingerprint production assets.
- Use Bootstrap components and the tokens in `frontend/src/styles/main.scss` before adding custom
  component CSS. Maintain the Grundfos-inspired treatment in both Bootstrap `light` and `dark`
  modes.
- Keep the interface restrained and functional: clear hierarchy, generous white space, square
  edges, and limited decoration. Avoid gradients, floating cards, fake brand marks, and generic
  marketing-page patterns.
- Treat borders as neutral structural separators. Do not add accent-colored border highlights,
  branding stripes, or colored panel edges to headers, navigation, cards, sidebars, or content.
- Preserve keyboard access, visible focus, semantic HTML, labels, and reduced-motion support.
- Use plain JavaScript for small behavior. Add a framework only after an architecture decision.
- Do not add local or bundled proprietary font files. Load an approved Grundfos font from the
  organization's CDN using either the HTML link or top-level SCSS import documented in
  `docs/style-guide.md`, then assign its family through `--app-font-family`. Never enable both CDN
  loading methods at the same time.

## Quality and delivery rules

- Before proposing completion, run `ruff check .`, `ruff format --check .`, both djLint checks,
  `pytest --cov=app`, and `npm run check`.
- Format Python with Ruff, Jinja with djLint, and JS/SCSS/JSON/Markdown/YAML with Prettier.
- Keep the Azure promotion model unchanged: only `dev` builds and publishes the deployment ZIP, then
  deploys it to the `staging` App Service slot. `main` reruns Quality and swaps that staging slot into
  production without rebuilding. Before every swap, require staging's swappable deployment marker to
  match the reviewed `main` Git tree exactly. Pull requests and required validation apply to both
  branches.
- Keep Web App and resource-group names in the `flask-app-shared` variable group and secrets in App
  Service settings. The service-connection name is the one intentional non-secret YAML identifier.
- Treat documentation as part of every change. Before proposing completion, update the relevant
  README or file under `docs/` for every implementation, configuration, workflow, deployment, or
  visual change, including small setup and styling changes. Never leave documentation for a later
  task.
- When a maintained file or folder is added, moved, renamed, or removed, update
  `docs/project-files.md` in the same change.

## PMT implementation context

Before changing PMT functionality, read `PMT_IMPLEMENTATION_CONTEXT.md` and update it when behavior,
architecture, fields, contracts, routes, or tests change.

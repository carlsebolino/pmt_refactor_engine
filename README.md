# Flask Blueprint Starter

A small Flask application that is comfortable for a beginner today and has clear extension points
for a larger team tomorrow. It follows Miguel Grinberg's application-factory and blueprint pattern,
uses environment-based configuration, and builds a Bootstrap frontend with Vite.

## Start here

| If you want to…                                             | Read this                                                                |
| ----------------------------------------------------------- | ------------------------------------------------------------------------ |
| Set up and run the project with minimal technical knowledge | [Local development setup](docs/local-development-setup.md)               |
| Understand what every file and folder is for                | [Project files in plain language](docs/project-files.md)                 |
| Browse all available guides                                 | [Documentation home](docs/README.md)                                     |
| Add Flask features without breaking the structure           | [Architecture and scaling](docs/architecture.md)                         |
| Handle page and API failures consistently                   | [Graceful error handling](docs/error-handling.md)                        |
| Add optional Entra sign-in or Snowflake OAuth               | [Optional Entra and Snowflake plugins](docs/optional-entra-snowflake.md) |
| Change fonts, colors, spacing, or components                | [Interface style guide](docs/style-guide.md)                             |
| Configure pull requests and Azure deployment                | [Azure DevOps setup](docs/azure-devops.md)                               |
| Give an AI coding agent repository context                  | [AI agent instructions](AGENTS.md)                                       |

## What is included

- Flask application factory with `main` and `errors` blueprints
- Graceful HTML error pages and a consistent JSON error envelope for API routes
- Miguel Grinberg-style root `config.py`, `.env` loading, and `.env.example`
- Bootstrap customized with Grundfos-inspired colors, type, spacing, and light/dark themes
- Vite development server and fingerprinted production assets
- Ruff, djLint, ESLint, Stylelint, Prettier, pytest, pip-audit, and npm audit
- Shared VS Code recommendations, settings, debugger, and quality tasks
- Azure Pipelines quality gates, one `dev` artifact, and App Service slot-swap promotion
- Azure Repos pull-request and branch-policy setup instructions
- Repository-wide GitHub Copilot instructions
- Optional Microsoft Entra ID authentication, route permissions, and Snowflake OAuth client,
  disabled by default
- Product Maintenance Tool blueprints for MA creation, portfolio dashboards, detail/edit, lifecycle,
  prioritization, rejected-MA deletion, and comparison using deterministic in-memory Development data

## First setup on Windows

Install these tools first:

- [Python 3.12](https://www.python.org/downloads/)
- [Node.js 22 LTS](https://nodejs.org/)
- [Visual Studio Code](https://code.visualstudio.com/)
- Git

The committed `.python-version` and `.nvmrc` record the shared Python and Node major versions for
developers who use version managers.

Then open this folder in VS Code and accept the recommended extensions. In a PowerShell terminal:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
npm install
```

Generate a local secret with the following command, then paste the result after `SECRET_KEY=` in
`.env`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

`package-lock.json` is committed after the first dependency install so every developer and the
pipeline receives the same frontend dependency graph.

## Run the application

Vite and Flask run together during development. Start each command in its own VS Code terminal.

Terminal 1:

```powershell
npm run dev
```

Terminal 2:

```powershell
.\.venv\Scripts\Activate.ps1
flask --debug --app main:app run
```

Open <http://127.0.0.1:5001>. Vite serves frontend assets with hot reload on port 5173, while Flask
renders the Jinja pages. The health endpoint is <http://127.0.0.1:5001/health>.

The committed `.flaskenv` sets Flask's local port to 5001 because Windows reserves port 5000 on some
development machines. Keep using the same `flask --debug --app main:app run` command; Flask reads the
port automatically.

If PowerShell does not allow activation, call `.\.venv\Scripts\python.exe` in place of `python`;
changing the machine-wide execution policy is not required.

## Production-like local run

Build versioned static assets, then remove or blank `VITE_DEV_SERVER_URL` in `.env`:

```powershell
npm run build
flask --app main:app run
```

The generated `app/static/dist` directory is intentionally ignored because CI rebuilds it.

Gunicorn 23 is installed from `requirements.txt` for the Linux Azure App Service environment. The
pipeline starts the deployed application with:

```text
gunicorn --bind=0.0.0.0:8000 --workers=2 --timeout=120 main:app
```

Use the Flask command above for local Windows development; Gunicorn is the deployment server.

## Quality checks

Run all checks from VS Code with **Terminal → Run Task → Quality: all checks**, or run them directly:

```powershell
python -m ruff check .
python -m ruff format --check .
python -m djlint app/templates --check
python -m djlint app/templates --lint
python -m pytest --cov=app --cov-report=term-missing
npm run check
python -m pip_audit -r requirements.txt
npm audit --audit-level=high
```

To fix safe formatting issues:

```powershell
python -m ruff check --fix .
python -m ruff format .
python -m djlint app/templates --reformat
npm run format
```

Jinja HTML is handled by djLint rather than Prettier. VS Code formats template files on save, and
**Terminal → Run Task → Format: Jinja templates** formats the entire `app/templates` directory. The
`--check` and `--lint` commands above run locally and in every Azure pull-request validation build.

## Project map

```text
app/
├── __init__.py          # create_app and blueprint registration
├── main/                # example product-area blueprint
├── errors/              # application-wide error blueprint
├── plugins/             # optional Entra permissions and Snowflake OAuth integrations
├── templates/           # Jinja templates
├── static/dist/         # generated Vite build, not hand-edited
└── vite.py              # Vite dev server / manifest bridge
frontend/src/
├── main.js              # frontend entry and small UI behaviors
└── styles/main.scss     # Bootstrap and Grundfos-inspired design tokens
tests/                   # pytest tests using the app factory
config.py                # environment-backed configuration
main.py                  # Flask and Gunicorn entry point (`main:app`)
azure-pipelines.yml      # validation, packaging, and deployments
```

This is only the high-level map. The [project file reference](docs/project-files.md) explains every
maintained file, including configuration, tests, editor settings, documentation, and generated or
private files. The [documentation home](docs/README.md) provides reading paths by role and task.

The deployment pipeline builds the deployable ZIP once from `dev`, deploys it to the staging slot,
records its Git revision, and promotes that tested code only when staging's Git tree exactly matches
the reviewed `main` tree. It then swaps staging with production and never rebuilds a separate
production artifact.

## Brand note

The restrained navy, blue, white-space, and typography treatment is inspired by public Grundfos
visual characteristics; it is not an official design system. The application uses Arial/Helvetica
fallbacks until an approved Grundfos font stylesheet is loaded from your organization's CDN and its
family name is assigned to `--app-font-family`. Proprietary font files and official brand assets are
not distributed with this repository. See the [interface style guide](docs/style-guide.md) for the
CDN setup and visual rules.

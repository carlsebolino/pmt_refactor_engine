# Documentation home

Use this page as the table of contents for the project. Each guide names its audience and focuses on
one job, so you do not need to read everything before getting started.

## Choose your path

| You are…                         | Start here                                                          | What it helps you do                                                              |
| -------------------------------- | ------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| New to development               | [Local development setup](local-development-setup.md)               | Install the tools, start the app, and solve common setup problems.                |
| Trying to understand the folders | [Project files in plain language](project-files.md)                 | Learn what every maintained file does and which files are generated or private.   |
| Adding Flask behavior            | [Architecture and scaling](architecture.md)                         | Add blueprints, configuration, services, and integrations in the correct place.   |
| Handling route or API errors     | [Graceful error handling](error-handling.md)                        | Return safe HTML pages or consistent JSON while preserving HTTP semantics.        |
| Adding Entra or Snowflake        | [Optional Entra and Snowflake plugins](optional-entra-snowflake.md) | Enable sign-in, permission-protected routes, and token-based queries safely.      |
| Changing the interface           | [Interface style guide](style-guide.md)                             | Apply the typography, color, spacing, border, theme, and accessibility rules.     |
| Running or fixing quality checks | [Development and quality](development.md)                           | Use the formatters, linters, tests, audits, and VS Code tasks.                    |
| Configuring releases             | [Azure DevOps setup](azure-devops.md)                               | Protect branches, validate pull requests, deploy staging, and swap to production. |
| An AI coding agent               | [`AGENTS.md`](../AGENTS.md)                                         | Follow the repository routing, safety, verification, and documentation contract.  |
| Rebuilding or operating PMT      | [Product Maintenance Tool](pmt.md)                                  | Understand PMT roles, routes, temporary data, repository boundaries, and limits.  |

## How the guides fit together

```text
README.md
  └─ docs/README.md                 documentation menu
      ├─ local-development-setup.md first-time setup
      ├─ project-files.md           file and folder reference
      ├─ architecture.md            application design
      ├─ error-handling.md          graceful page and JSON API failures
      ├─ optional-entra-snowflake.md optional authentication and data access
      ├─ style-guide.md             interface design rules
      ├─ development.md             quality and tooling
      └─ azure-devops.md            delivery and governance

AGENTS.md                           instructions for AI coding agents
.github/copilot-instructions.md     GitHub Copilot repository rules
```

## Why there are two AI instruction files

`AGENTS.md` and `.github/copilot-instructions.md` serve overlapping but different clients:

- `AGENTS.md` gives compatible coding agents a portable workflow, file-routing map, safety rules,
  and verification checklist.
- `.github/copilot-instructions.md` is GitHub Copilot's repository-wide instruction file. Some
  Copilot features, notably code review, use it even when they do not support `AGENTS.md`.

Keep both concise, compatible, and free of conflicting rules. GitHub maintains a
[custom-instructions support matrix](https://docs.github.com/en/copilot/reference/custom-instructions-support)
showing which Copilot features read each file type.

## Documentation standard

Documentation is part of the implementation, not a follow-up task.

- Update the relevant guide whenever behavior, setup, configuration, styling, deployment, or
  workflow changes.
- Update [Project files in plain language](project-files.md) whenever a maintained file or folder is
  added, moved, renamed, or removed.
- Write for a reader who has not seen the project before. Define an unfamiliar term the first time
  it appears.
- Keep commands copyable and use the repository's real filenames, ports, and task names.
- Never place passwords, keys, connection strings, or contents from `.env` in documentation.

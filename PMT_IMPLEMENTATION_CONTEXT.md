# PMT Implementation Context

## Purpose

This document is the handover source for the rebuilt Product Maintenance Tool in GF_PMTT. It records implemented behavior, architecture, field mappings, rules, tests, limitations, and backlog for developers and future AI agents.

## Repository authority

- GF_PMTT is authoritative for application architecture and deployment.
- Legacy is read-only evidence for PMT functionality and business intent.
- Grundfos_Design_Manual is read-only visual authority; approved assets may be copied into maintained frontend source locations.

## Applicable repository instructions

- Read AGENTS.md and `.github/copilot-instructions.md` before PMT changes.
- Preserve the Flask application factory and blueprints, shared errors, Vite, configuration, and Azure pipeline.
- Use temporary in-memory server data plus browser localStorage for local activities; no SQLite, runtime Excel, or speculative database.
- Update maintained documentation and `docs/project-files.md` for every maintained file change.
- Follow `docs/style-guide.md` and the approved Grundfos palette/assets.

## Current architecture

GF_PMTT remains Flask + Jinja + Vite. The PMT feature is an `app/pmt` blueprint backed by a database-independent repository contract, an in-memory implementation, deterministic fixtures, domain rules, and application services.

## Implemented functionality

- PMT landing, create MA, portfolio table/dashboard, detail, edit/enrich, mature lifecycle, prioritization, rejected deletion, and two-MA comparison are implemented.
- Development roles: User, PMT Member, Admin. Role switching uses a signed Flask session and backend authorization. Outside Development all visitors temporarily receive Admin, including anonymous visitors; external access restrictions are required.
- Deterministic in-memory repository with seed data, create/list/get/update/delete, filters, history, and version numbers.
- Numeric zero is preserved; collection fields use lists; Purpose 1/2 hierarchy is centralized.
- Shared Flask/Jinja/Vite shell and shared error handling remain in place.

## Functional parity matrix

| Capability         | Legacy behavior                   | GF_PMTT behavior                                                                                       | Result                       | Evidence                                     |
| ------------------ | --------------------------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------- | -------------------------------------------- |
| Create MA          | IL1 creation                      | Server-validated IL1 form and in-memory repository                                                     | PARITY                       | app/pmt/routes.py, forms.py, services.py     |
| Portfolio          | Table, filters, dashboards        | Shared filters plus four configurable, date-filtered charts and stacked monthly/yearly financial views | IMPROVED                     | app/templates/pmt/portfolio.html             |
| MA detail/edit     | Read/edit based on role           | Read detail plus PMT Member/Admin edit                                                                 | PARITY                       | activity_detail.html, activity_form.html     |
| Lifecycle          | Sequential IL1-IL5                | Sequential backend transitions and history                                                             | PARITY                       | domain.py, services.py                       |
| Priority           | Backlog/Prioritized/Rejected      | Admin decisions and history; IL2-to-IL3 promotion is a separate action                                 | IMPROVED                     | prioritization.html, priority_decision route |
| Comparison         | Two slots and independent removal | Session-bound slots with first-free/add and independent replace/remove                                 | PARITY                       | compare.html, compare route                  |
| Rejection/deletion | Admin rejected deletion           | Admin-only in-process delete with reset on restart                                                     | PARITY                       | delete route and repository                  |
| Real persistence   | Legacy SQLite prototype           | Explicitly deferred to operational database decision                                                   | DEFERRED_EXTERNAL_DEPENDENCY | docs/pmt.md                                  |
| Entra production   | Legacy untrusted demo role        | Template Entra remains optional; PMT Development role is separate                                      | DEFERRED_EXTERNAL_DEPENDENCY | app/plugins boundary                         |
| Attachments        | Legacy metadata placeholder       | Temporary in-process upload/download; durable storage remains deferred                                 | PARTIAL                      | app/pmt/routes.py, services.py               |

## Tests

Dashboard tests parse the embedded JSON and check all 17 shared filter keys independently of line breaks between script attributes.

Focused PMT tests cover roles, numeric zero, workbook purpose hierarchy, conditional requirements, field locks, lifecycle, priority history, rejection/deletion, route access, shared filters, portfolio, dashboards, comparison, create/edit, and the temporary deployed Admin default.

## Out of scope

No SQLite, runtime Excel, operational localStorage persistence, Azure SQL, production Entra registration, Snowflake, Blob storage, Where Used, or enterprise lookups.

## Open decisions

- Later-stage IL3-IL5 mandatory fields need business confirmation.
- Operational Azure database and identity mapping require approved platform decisions.

## Known defects and risks

- Legacy defects are not reproduced: display-save mismatch, PMT Member IL2-to-IL3 promotion, arbitrary row caps, timestamp ID collisions, async priority stale UI, and untrusted role header.
- Future enterprise dependencies remain interfaces and placeholders only.

## File ownership

- Backend: app/pmt/domain.py, services.py, repositories.py, in_memory_repository.py, fixtures.py.
- Frontend: frontend/src/main.js, main.scss, templates under app/templates/pmt.
- Joint review: routes, forms, PMT context, repository contract.

## Work log

### 2026-12-16 — Configurable portfolio dashboard

- Summary: Replaced the portfolio dashboard's static breakdown lists with four configurable Chart.js widgets. Each widget selects a PMT attribute, activity count or savings/CAPEX/OPEX/revenue measure, and bar/doughnut/pie/polar-area presentation; choices persist in browser localStorage.
- Date range: Added two independent handles on a single track below the page banner, with a centered selected-month label and a continuous step for every calendar month between the earliest and latest impact months. Neither handle moves its peer; the blue fill marks only the interval between them. The selected range filters all charts, while the default All dates view continues to include activities without valid impact months in attribute charts.
- Filter clarity: Isolated the month slider beneath the sticky filter panel. Moved amber, dark-text record-filter summaries into the page banners for portfolio table, Dashboard, and Prioritization; create/edit and Mature Activity banners summarize visible-field filters. Added explicit summary wording for every shared filter, including hierarchical purpose, involved-function scope, ownership, status, product, search, and date ranges.
- Financial view: Added selectable savings, CAPEX, OPEX, and revenue metrics; monthly/yearly intervals; division or initiating-function stacks; and period/cumulative totals. Values assigned to multiple divisions, functions, PMTs, or product lines remain in one unallocated category rather than being duplicated. Each graph has a data-table alternative.
- Files changed: `app/templates/pmt/portfolio.html`, `app/templates/pmt/prioritization.html`, `app/templates/pmt/activity_form.html`, `app/templates/pmt/mature.html`, `frontend/src/main.js`, `frontend/src/styles/main.scss`, `package.json`, `package-lock.json`, `tests/test_pmt.py`, `docs/pmt.md`, `docs/style-guide.md`, and this context.
- Verification: 111 pytest tests passed with 89.58% app coverage; Ruff lint/format, both djLint checks, and `npm run check` passed. The Vite production build includes Chart.js; existing static font and icon references remain runtime-resolved as before. Dashboard and complete filter-key coverage are included in the full suite.
- Live check: Filtered Flask dashboard and Vite entry returned HTTP 200; the rendered route includes four chart widgets, a single month track with two handles and a centered range label, four measure selectors, and serialized active-filter data. Graphical interaction and screenshot verification were not available in this session.
- Remaining: Verify chart selection, slider interaction, theme rendering, and responsive layout in a real browser. Approved financial allocation rules, lifecycle breakdown, other-cost metric, and duplicate-record warnings remain open.

### 2026-12-10 — Editable maturity fixtures and readiness

- Enabled temporary, version-checked maturity edits for Development legacy fixtures, without modifying original legacy files or enabling legacy deletion. Admins can prioritize these fixtures in Development; other legacy routes retain their existing restrictions.
- Added non-persisting server-side readiness checks, individual missing-field highlights, and a Mature Activity button enabled only when the same transition checks pass. Historical purpose pairs remain unchanged unless the user selects a valid current pair.

### 2026-12-10 — Sticky top ribbon

- Kept the shared top ribbon visible during page scrolling, including role switching and the filters available on each page.

### 2026-12-10 — Inline maturity workflow

- Reused the create/edit activity fields and top-bar filters on Mature Activity, with a responsive phase display and next-stage readiness feedback. Required markers use the target phase; update locks use the current phase.
- Added version-checked atomic save-and-advance using the existing domain rules, permission checks, and field locks. Legacy records remain read-only; complex IL2-to-IL3 progression still requires Admin prioritization and promotion. Failed advances do not persist submitted changes.
- Rechecked the supplied workbook's phase matrix as read-only reference. Conditional and TBD rows remain subject to the existing documented business decisions; no runtime workbook dependency was added.

### 2026-12-10 — Portfolio activity overlay

- Portfolio rows open a native, scrollable activity dialog containing lifecycle stages, attributes, histories, and available actions. The direct detail page remains the no-JavaScript and modified-click fallback; the lifecycle pie icon was removed.

### 2026-12-10 — Portfolio table rows

- Replaced the Actions column with Phase, extended each activity's detail link across its row, and added theme-aware hover and keyboard-focus highlighting.

### 2026-12-10 — Filter Enter action

- Made Apply filters the default submit action so Enter applies the current portfolio or prioritization filters rather than clearing them.

### 2026-12-10 — Integrated search control

- Combined the portfolio and prioritization search-field selector with the search input, retaining the existing multiselect and filtering behavior.

### 2026-12-10 — Portfolio filter options

- Replaced separate title and ID inputs with search scoped to selectable ID, title, and description fields. No selection searches all three.
- Functions and divisions now offer multiselects; purpose levels use linked single selects. Historical repository values remain available. Shared filters persist across the portfolio table, dashboard, and prioritization queue, with OR within multiselects and AND across filters.

### 2026-12-10 — Activity entry controls

- Create uses the signed-in Entra name as initiator and initial driver, with an explicit Development fallback when Entra is disabled. Initiator is preserved on edit; driver remains editable afterwards. Entra browser restoration requires the current identity and rejects other initiator names.
- Functions and divisions use matching checkbox multiselects; the displayed None option retains its historical stored value. Divisions offer CBS, DBS, IND, WU, and Service while retaining historical selections.
- Attachments support a single upload up to 5 MB, temporary in-process bytes, safe downloads, and replacement. They are lost on restart or across workers; restored local records do not claim a lost temporary file. No durable attachment store or production document access-control model is provided.

### 2026-12-10 — Required field markers

- Styled activity form required-field asterisks with the Grundfos signal-red token in light and dark themes.

### 2026-12-10 — Activity form section headings

- Aligned semantic section legends within the create and edit form boxes while preserving fieldset grouping.

### 2026-12-10 — Activity form filter panel

- Moved the create and edit form filters into a top-bar panel matching the portfolio filter. The Section and Requirement controls filter fields immediately, with Clear all, Done, and an active-filter count; form values remain unchanged.

### 2026-12-10 — Removed self-service pages

- Removed the Where Used Analysis and Analysis in Progress pages, routes, navigation, and browser behavior. Existing browser-stored requests are not deleted.
- Historical entries below describe prior behavior and do not indicate that these pages remain available.

### 2026-12-10 — Legacy workflow comparison

- Summary: Compared the legacy workflows with the Flask PMT. Where Used now accepts all IL1 phases and replaces repeated requests; successful requests are restored from browser storage. Comparison slots retain their positions when independently removed. Restored local activities refresh the page, deleted activities are removed from local browser storage, and the financial view supports ordered cumulative or period totals and reports exclusions.
- Security: Dashboard labels are rendered as text, and failed Where Used submissions are not persisted.
- Remaining limitations: Activity edits and lifecycle decisions are not guaranteed to survive a Flask restart. Financial lifecycle stacks, other costs, and duplicate warnings remain unavailable. This is not a claim of full legacy parity.

### 2026-12-09 — PMT rebuild implementation

- Summary: Implemented PMT blueprint, domain, repository contract, in-memory fixtures/services, role-aware UI, lifecycle, priority, compare, and docs.
- Files changed: app/pmt; app/templates/pmt; app/**init**.py; app/main/routes.py; frontend/src/main.js; frontend/src/styles/main.scss; tests/test_pmt.py; docs/pmt.md; PMT_IMPLEMENTATION_CONTEXT.md; pyproject.toml; README.md; docs project references.
- Decisions: no SQLite, no runtime Excel, no operational database, no speculative Azure database, and no Entra registration.
- Tests: 77 pytest tests passed; Ruff and djLint passed; npm check passed.
- Remaining work: install Node.js 22, run npm quality/build, run visible browser create/role/lifecycle workflow with Vite running, and confirm unresolved later-stage fields with business owner.

### 2026-12-09 — Detailed lifecycle and browser functionality

- Summary: Added IL1.1–IL5 detailed stages, legacy read-only enforcement, local browser activity/analysis/theme persistence, Where Used tracking, portfolio purpose/status columns, pie/financial dashboard views, and form field filters.
- Files changed: app/pmt/domain.py, services.py, routes.py, in_memory_repository.py, forms.py, fixtures.py; app/templates/pmt; frontend/src/main.js; frontend/src/styles/main.scss; docs/pmt.md; tests/test_pmt.py.
- Decisions: Complex IL2→IL3 promotion requires prioritization; prioritization itself does not promote; legacy fixtures are read-only; browser local activity data is re-synchronized through an API endpoint.
- Tests: 77 pytest tests passed; Ruff and djLint passed; npm lint/style/Prettier/Vite build passed.
- Remaining work: complete live browser workflow verification, workbook field master confirmation, and extended financial duplicate/exclusion reporting.

### 2026-12-10 — Agent handover prompt

- Summary: Added `.github/prompts/pmt-continuation-handover.prompt.md` as a workspace prompt for continuing PMT implementation with repository-safe handover instructions.
- Files changed: `.github/prompts/pmt-continuation-handover.prompt.md`, `docs/project-files.md`, `PMT_IMPLEMENTATION_CONTEXT.md`.
- Decisions: The prompt is workspace-scoped and parameterized with a next-subtask input.
- Tests: No runtime behavior changed; documentation and frontmatter manually verified.
- Remaining work: Invoke the prompt for the next assigned PMT subtask.

### 2026-12-10 — Continuation validation

- Summary: Checked the running development endpoints and focused PMT test suite while continuing the handover's first priority, live workflow verification.
- Files changed: `PMT_IMPLEMENTATION_CONTEXT.md` only; no application behavior changed.
- Verification: `/health`, `/pmt/`, and Vite's `/@vite/client` returned HTTP 200; `pytest -q tests/test_pmt.py` passed (12 tests).
- Browser workflow: NOT VERIFIED. Browser automation was unavailable in this session. A shell-driven create/transition probe did not complete reliably and is not evidence of functional success or failure. No visual, localStorage, or end-to-end browser result is claimed.
- Quality checks: Ruff lint/format, both djLint checks, all 77 pytest tests (83.05% coverage), and `npm run check` passed. The Vite build reported unresolved-at-build-time `/static` font/icon references that are retained for runtime resolution.
- Remaining work: Run the create, role, lifecycle, prioritization, and comparison flows in a real browser, including localStorage persistence, then update the parity matrix with observed results.

### 2026-12-10 — Workbook field and purpose alignment

- Summary: Used the newly supplied workbook as a read-only reference. Reorganized the form into Description, Resources, Time, Financials, and Status; replaced purpose choices with `Activity purpose` rows 4–23; aligned supported Simple/Complex requirements and explicit phase update locks with `Activity phases & Data_v2`; added the missing date, people, plant, and review fields. Removed the portfolio phase column and abbreviated action labels, while retaining historical `MA-` identifiers and legacy values.
- Files changed: `app/pmt/domain.py`, `forms.py`, `services.py`, `routes.py`, `app/templates/pmt/activity_form.html`, `activity_detail.html`, `mature.html`, `portfolio.html`, `prioritization.html`, `frontend/src/main.js`, `frontend/src/styles/main.scss`, `tests/test_pmt.py`, `docs/pmt.md`, `docs/project-files.md`, `docs/style-guide.md`, and this context. The supplied workbook was not modified or loaded at runtime.
- Decisions: An attachment is optional at IL1.1 and required for Complex activities from IL1.2, interpreting its overall mandatory flag alongside the optional IL1.1 cell. Explicit workbook update locks are enforced; TBD or uncertain cells are not promoted to hard rules. Finance approval is optional. Legacy records remain read-only and are not reclassified.
- Functional parity: The existing table already had separate purpose columns, Functions Involved, text-only status colors, and title filtering. The lifecycle phase column is now removed. The mobile navigation stacks above the workspace, and status colors differ by theme. A headless Edge smoke check rendered the create form and confirmed its initial required indicator; a complete interactive browser workflow remains unverified.
- Verification: 18 focused PMT tests and 83 full-suite tests passed (84.52% coverage); Ruff, both djLint checks, and `npm run check` passed. The Vite build retains runtime references for static fonts and an icon.
- PMTs involved: now a checkbox dropdown (like Functions involved) on create, mature, and the portfolio filter, using the fixed `PMTS_INVOLVED` list in `app/pmt/domain.py`; existing values outside the list stay selectable. The `pmts` filter is multi-value.
- Product lines involved: same checkbox dropdown using `PRODUCT_LINES_INVOLVED` (`"CODE - Description"` entries) on create, mature, and a new multi-value `product_lines` portfolio filter.
- Seed data: `app/pmt/fixtures.py` holds 15 made-up activities (MA-100001 to MA-100015) that use only option values from the Activity Data points workbook and the in-app option lists (divisions, PMTs, product lines, functions, purposes, complexity).
- Known gaps: Functional-role conditional requirements, divisional splits, priority-score calculation, and uncertain update permissions need business confirmation. Historical browser records with previous purpose labels need a reviewed migration; browser synchronization does not guarantee persistence of later edits or lifecycle decisions. Attachments are metadata only.
- Next recommended subtask: Verify the complete Simple and Complex create/edit/maturity workflows and both themes in a real browser, including localStorage and the workbook's pending business decisions.

### 2026-12-10 — Shared filters and visual refinement

- Summary: Moved portfolio and prioritization filters into a shared top-bar panel. Filters persist in the signed session across both views and portfolio table/dashboard navigation; the IL2 queue applies the same filters and its IL2 restriction. Dashboard aggregates now honor the active filters.
- Visual changes: Refined spacing, form and table hierarchy, neutral separators, dark-mode button contrast, and responsive filter layout using the legacy page as read-only inspiration.
- Files changed: `app/pmt/routes.py`, `repositories.py`, `in_memory_repository.py`, `services.py`, `app/templates/base.html`, `app/templates/pmt/portfolio.html`, `prioritization.html`, `frontend/src/main.js`, `frontend/src/styles/main.scss`, `tests/test_pmt.py`, `docs/pmt.md`, `docs/style-guide.md`, and this context.
- Verification: 20 focused PMT tests and 85 full-suite tests passed (84.76% coverage); Ruff, both djLint checks, and `npm run check` passed. The Vite build retains runtime references for static fonts and an icon.
- Browser verification: Headless Edge rendered the portfolio at desktop and narrow window sizes; full interactive filter-panel and exact mobile-viewport verification were not available in this session.

### 2026-12-10 — Sidebar identity

- Summary: Replaced the placeholder sidebar identity with the authenticated Entra user's name and email, falling back to preferred username when email is absent. Signed-out users see an explicit signed-out state and, when Entra is enabled, a sign-in link. The identity also remains visible on narrow screens.
- Files changed: `app/templates/base.html`, `frontend/src/styles/main.scss`, `tests/test_main.py`, `tests/test_entra_auth_plugin.py`, `docs/optional-entra-snowflake.md`, `docs/style-guide.md`, and this context.
- Security and dependencies: This is display-only and does not enable Entra, add Graph permissions, protect PMT routes, or map Entra roles to PMT roles. Profile values come from the existing server-side user model; tokens are not rendered. Entra configuration and the production shared user store remain prerequisites for real sign-in.
- Verification: 87 tests passed (84.76% app coverage); Ruff, both djLint checks, and `npm run check` passed. Tests simulate the Entra callback; a real tenant sign-in was not verified. The Vite build retained runtime references to existing static fonts and an icon.

## Next backlog

### Frontend

- Goal: complete live browser verification of dashboard chart customization, date range, financial views, create, role, lifecycle, prioritization, comparison, and localStorage persistence; then refine responsive verification and add component-level purpose/theme/browser behavior tests.
- Dependencies: Node.js 22 and installed npm dependencies.
- Likely files: frontend/src/main.js, frontend/src/styles/main.scss, app/templates/pmt.
- Recommended owner: Developer A.
- Joint review: role visibility and lifecycle/priority contract.

### Backend/domain

- Goal: confirm IL3-IL5 mandatory fields and implement remaining stage validations if required.
- Dependencies: approved PMT attribute workbook/business confirmation.
- Likely files: app/pmt/domain.py, services.py, fixtures.py.
- Recommended owner: Developer B.
- Joint review: lifecycle and field contract changes.

### Joint contracts

- Goal: formalize MA DTO/form-to-domain mapping and repository transition semantics.
- Dependencies: future database and API decisions.
- Likely files: app/pmt/forms.py, repositories.py, services.py.
- Joint review: Developer A and Developer B.

### Azure/platform

- Goal: run npm quality/build and deploy only through the unchanged Azure pipeline model.
- Dependencies: Node.js and Azure environment decisions.
- Likely files: azure-pipelines.yml, vite.config.js, docs/azure-devops.md.
- Joint review: release owner.

### Database

- Goal: select operational Azure database, identity/network/driver/ORM/migration approach, then implement repository adapter.
- Dependencies: organizational architecture decision.
- Likely files: future app/pmt adapter and config/migrations only after approval.
- Joint review: Backend, database, platform owners.

### Authentication

- Goal: map Entra roles to User/PMT Member/Admin and production shared identity store.
- Dependencies: Entra app registration and role assignment.
- Likely files: app/plugins/entra_auth, app/pmt/permissions.py, app/pmt/routes.py.
- Joint review: authentication and PMT owners.

### External integrations

- Goal: add only approved enterprise reference and attachment/Where Used integrations.
- Dependencies: Azure/Snowflake/file storage decisions.
- Likely files: future app/adapters and service modules.
- Joint review: domain and platform owners.

## Design implementation

- Shared shell uses a 244-pixel left sidebar and compact top bar inspired by the Legacy Activity Management page.
- Uses approved Dark Blue, Navy, Ice Grey, Mist Blue, Signal Orange, and icon assets.
- Theme control is icon-only with approved moon/sun assets.
- Light and dark surfaces avoid black page backgrounds and use neutral structural borders.
- Typography uses approved Grundfos TheSans Regular/Bold WOFF2 and Italic/Extra-Light TTF files copied into app/static/fonts.

## Development data behavior

Local Maintenance Activities are persisted in browser localStorage. The Flask process also holds deterministic seed and synchronized local records temporarily. Browser data is restored after Flask restart through the local-activity sync endpoint; clearing browser storage removes local records.

## Lifecycle rules

Supported stages are IL1.1 Describe, IL1.2 Backoffice Review, IL1.3 Functional Review, IL2 Prioritization & Planning, IL3 Detailing, IL4 Implementation, and IL5 Completed. Older IL1 records normalize to IL1.1.

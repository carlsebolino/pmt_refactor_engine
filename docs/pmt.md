# Product Maintenance Tool

The PMT feature extends the GF_PMTT Flask starter with Maintenance Activity creation, portfolio views, lifecycle management, prioritization, and comparison.

## Development data

PMT records include deterministic in-process legacy-style fixtures and browser-persisted local Maintenance Activities. Server fixtures reset with Flask; browser local activities remain until browser storage is cleared and are re-synchronized after restart. This is temporary and not operational persistence.

## Role switching

Only `APP_ENV=development` exposes the role selector:

- User: create, search, filter, view, and dashboard access; no edit or mature actions.
- PMT Member: all User capabilities, edit/enrich, and mature IL1-IL5 except IL2 to IL3 approval.
- Admin: PMT Member capabilities plus prioritization, reject/backlog decisions, deletion of rejected activities, promotion, and comparison.

Outside Development, all visitors temporarily receive the Admin role, including anonymous
visitors. Role switching remains disabled, and Entra roles are not mapped to PMT roles. Restrict
access to deployed environments externally until proper authorization replaces this temporary
default. Existing sign-in requirements for creating activities and read-only restrictions on
legacy fixtures still apply.

## Main routes

- `/pmt/` landing
- `/pmt/activities/create` create a Maintenance Activity
- `/pmt/portfolio` table/dashboard portfolio
- `/pmt/activities/<id>` detail
- `/pmt/activities/<id>?overlay=1` detail fragment used by the portfolio overlay
- `/pmt/activities/<id>/attachment` download the temporary attachment
- `/pmt/activities/<id>/edit` PMT Member/Admin edit
- `/pmt/activities/<id>/maturity-check` non-saving maturity readiness check
- `/pmt/mature` exact-ID lifecycle workflow
- `/pmt/prioritization` Admin queue and decisions
- `/pmt/compare` comparison of two Maintenance Activities

## Shared filters

The top-bar filter panel is available in the portfolio and prioritization queue.
The top-bar filter button is centred in the banner. Filters apply as soon as a selection changes
(text fields apply shortly after typing stops), and fields with an active filter are highlighted in
dark Grundfos blue, and the active-filter count on the button is a red circle. Filters are stored in the current signed Flask session, so they remain in effect when moving between
these views or between the portfolio table and dashboards. Clear all removes the shared filters.
Pressing Enter in a filter text field also applies the current selections.
The prioritization queue additionally shows only IL2 activities; a conflicting lifecycle filter
therefore produces an empty queue. Dashboard counts use the same filtered activities.

The dashboard reads all 17 shared filter fields from the `portfolio-filter-summary-data` JSON
script, including fields with no selection. The dashboard tests check the parsed keys and values
so wrapping the script tag across lines does not change the result.

The portfolio table shows each activity's lifecycle phase. Selecting a row opens a scrollable
activity overlay without leaving the portfolio. Escape or the close button returns focus to the
activity link. The direct detail page remains available for modified clicks, unsupported browsers,
and when the overlay cannot load.

The search field selector is integrated into the text input and can limit search to any combination
of ID, title, and description; leaving the search-field selection empty searches all three. Functions
and divisions allow multiple selections, matching any selected value within each dropdown. Different
filters are combined together. Purpose levels use
single-select dropdowns, with Level 2 choices limited by Level 1. Filter options include historical
values found in the repository as well as current create-form choices.

Create, edit, and populated Mature Activity forms have their own top-bar filter panel with Section
and Requirement dropdowns. They filter the visible fields immediately without changing the form
values; Clear all resets both dropdowns, and Done closes the panel. These form filters are separate
from portfolio filters. On the maturity page, required markers describe the next stage while update
locks reflect the current stage.

The dashboard has four configurable chart widgets. Each widget can chart a portfolio attribute
(lifecycle, status, priority, complexity, initiating function, purpose, division, function, PMT, or
product line) using activity count, savings, CAPEX, OPEX, or revenue, as a bar, doughnut, pie, or
polar-area chart. Widget choices and the reporting period are saved in the current browser's local
storage. Shared portfolio filters still apply before dashboard dates and charts. Financial values
grouped by multi-valued attributes are kept in a single unallocated category rather than counted
against every selected value.

The reporting-period control has two handles on one track and a centered month-range label. It
steps through every month from the earliest to the latest valid financial impact month, including
months without matching activities, and filters every dashboard chart. The default **All dates**
range includes activities without a valid impact month in the attribute charts; narrowing the range
excludes those activities. The financial overview offers savings,
CAPEX, OPEX, or revenue by month or year, split by division or initiating function, with period or
cumulative totals. It reports records plotted and excluded and includes an accessible data table for
each chart. Activities assigned to multiple divisions appear under **Multiple divisions
(unallocated)**; the dashboard does not invent allocation percentages or duplicate their financial
values across divisions. The current view does not yet include the legacy chart's lifecycle
breakdown, other-cost metric, duplicate-record warnings, or approved divisional allocations.

When portfolio filters are active, the portfolio table, Dashboard, and Prioritization page display a
prominent filtered-results summary inside the page banner. It gives the resulting activity count and
a readable list of every applied filter and date range. Purpose and involved-function filters are
written as a natural relationship, for example, “2 Cost-out activities within AME/Plant.” A single
initiating-function filter is summarized directly, for example, “1 activity from Inline in the
selected range.” The full shared-filter wording is:

| Filter                 | Summary wording                                                |
| ---------------------- | -------------------------------------------------------------- |
| Purpose Level 1        | `{count} [Purpose Level 1] activities`                         |
| Purpose Level 2        | `{count} [Purpose Level 1]: [Purpose Level 2] activities`      |
| Functions involved     | `within [Functions involved]`                                  |
| Initiating function    | `{count} activities from [Initiating function]`                |
| Divisions involved     | `{count} activities in [Divisions involved]`                   |
| PMTs involved          | `{count} activities managed by [PMTs involved]`                |
| Product lines involved | `{count} activities for product line [Product lines involved]` |
| Lifecycle phase        | `{count} activities at [Lifecycle stage]`                      |
| PMT priority           | `{count} activities with priority [value]`                     |
| Complexity             | `{count} [Simple/Complex] activities`                          |
| Activity status        | `{count} activities with status [value]`                       |
| Product numbers        | `{count} activities affecting product numbers [values]`        |
| Purchasing function    | `{count} activities handled by [purchasing function]`          |
| Category manager       | `{count} activities managed by [category manager]`             |
| Activity driver        | `{count} activities driven by [person]`                        |
| Search                 | `{count} activities matching “[term]” in [selected fields]`    |
| Date range             | `from [start] to [end]`                                        |

Multiple filters are composed into the same result sentence, separated by commas, with other active
values listed beside it. Multiple selected values are joined with “and.” Create, edit, and Mature
Activity pages summarize their Section and Requirement filters as visible fields instead of activity
counts. The top-bar filter panel overlays the month slider when opened.

## Lifecycle stages

- IL1.1 Describe
- IL1.2 Backoffice Review
- IL1.3 Functional Review
- IL2 Prioritization & Planning
- IL3 Detailing
- IL4 Implementation
- IL5 Completed

Older IL1 records are treated as IL1.1.

Mature Activity displays the current and completed stages, the fields used for editing, and live
server-side checks for the next stage. Fields with missing or invalid values are highlighted, and
the Mature Activity button is enabled only when the checks pass. Save changes validates and saves
the current stage; Mature Activity validates the submitted values, permissions, field locks, and
the next stage in one version-checked update. Failed advances do not save partial changes. A complex
IL2-to-IL3 advance still requires Admin prioritization and an Admin to advance it. Completed
activities cannot advance. Attachment uploads follow the temporary storage limits described below.
An activity changed in another session must be reloaded before saving.

In Development only, PMT Members and Admins can update and mature legacy seed activities through
Mature Activity; Admins can prioritize them. These changes are temporary and reset when Flask
restarts. Original legacy files are never modified, and legacy deletion and the separate edit route
remain unavailable. Existing historical purpose values are retained; changed purpose values must
follow the current hierarchy. Outside Development, these fixture exceptions are not enabled.

## Workbook field structure

The form follows the Description, Resources, Time, Financials, and Status sections from
`PMT - Activity Data points, -Phases & -Types.xlsx`, sheet `Activity phases & Data_v2`. Purpose
choices come from rows 4–23 of `Activity purpose`. The workbook is a design reference, not a
runtime dependency. Existing legacy labels and `MA-` identifiers are retained as historical data.

Required fields depend on phase and Simple/Complex classification. Division, PMT, and product line
are required by IL1.2; Complex activities additionally need functions, impact figures, cost of
hours, and planning dates at their indicated phases. An attachment is optional at IL1.1 and treated
as required for Complex activities from IL1.2 because the workbook marks it mandatory overall but
does not identify a later mandatory phase. Cost-out requires estimated savings; Purchasing requires
an explicit MPI relevance answer, including No. Finance approval is optional. Field update locks
are enforced server-side where the workbook explicitly says updates are not possible.

The workbook marks functional-role requirements, divisional splits, the priority-score calculation,
and some later updates as conditional, TBD, or uncertain. These are not inferred as hard rules.
Previously stored local activities with old purpose
labels may require a reviewed migration before restoration or editing; legacy labels are not
silently reclassified.

New activities use the signed-in Entra user's name for both initiator and initial driver. When Entra
is enabled, sign-in is required to create an activity. With Entra disabled, Development uses the
explicit placeholder `Development user`; creation without a verified identity is unavailable
outside Development. The initiator is retained on edit and the driver can subsequently be updated.
Browser restoration requires an available identity and, when Entra is enabled, restores only records
whose initiator matches the current user's name.
Functions and divisions support multiple selections. Divisions offer CBS, DBS, IND, WU, and Service;
existing historical values remain visible during editing. The function option shown as None retains
the historical `None(FYI)` stored value for compatibility.

The form accepts one file up to 5 MB. File bytes are held only in Flask process memory, not browser
storage or the activity JSON. Downloads use an attachment response, and require sign-in when Entra
is enabled. Files are lost on restart and are not shared across workers; a restored activity must be
given a new file. Legacy attachment names do not imply that a file is available. This is prototype
storage, not an enterprise document service or production access-control model.

## Browser persistence

Successfully created local Maintenance Activities are stored in browser localStorage. Theme preference is also persistent. Legacy seed activities can be edited and prioritized only through the Development workflows above and cannot be deleted. Successful rejected-activity deletion removes the local browser copy when the portfolio loads. Browser synchronization is a prototype: subsequent edits and lifecycle decisions are not guaranteed to survive a Flask restart.

## Comparison

The comparison page has two independent slots. Removing an activity leaves the other slot in place;
the queue's Compare action fills the first empty slot, or replaces the second when both are full.

## Repository boundary

`app/pmt/repositories.py` defines the database-independent repository contract. `app/pmt/in_memory_repository.py` provides process-local storage and `app/pmt/services.py` contains application decisions. The future operational repository can implement the same contract without changing domain or route behavior.

## External limitations

No Azure SQL, SQLite, runtime Excel loading, Blob Storage, durable attachment storage, live Enterprise reference lookup, Power BI, Snowflake, or production Entra configuration is implemented.

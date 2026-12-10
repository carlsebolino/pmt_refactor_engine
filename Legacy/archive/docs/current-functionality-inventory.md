# Current Functionality Inventory

This inventory records the behavior present before the API/SQLite refactor. The implementation retains the existing HTML presentation and routes operational persistence through the local API.

| Existing behavior                                            | Data/runtime dependency                 | Refactor treatment                                                                                     |
| ------------------------------------------------------------ | --------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| User, PMT Member, Admin perspectives and local role switcher | Browser-selected role                   | Preserved; role is sent as a development header and checked by the backend.                            |
| Create MA                                                    | Form fields and `pmtLocal`              | Form retained; API creates the local activity in SQLite.                                               |
| Activity Portfolio table and filters                         | Workbook rows + localStorage            | Views/filters retained; API paginates data and browser applies existing UI filters.                    |
| Portfolio dashboards and financial/pie views                 | In-memory activity collection, Chart.js | Preserved, now populated from API.                                                                     |
| Legacy Excel loading                                         | Browser fetch + SheetJS                 | Replaced by explicit backend first-sheet import with row audit; workbook remains unchanged/read-only.  |
| IL1–IL5 phase details and mandatory fields                   | Frontend `FIELDS` plus UI checks        | UI checks retained; service validates transitions server-side and records history.                     |
| Admin prioritization, Backlog/Prioritized/Rejected           | UI role checks and local activity state | Dedicated Admin endpoint, mandatory IL2 checks, priority history, and API authorization.               |
| Prioritization status filters and detailed MA view           | In-memory data                          | Preserved over the API-loaded collection.                                                              |
| Two-MA comparison and queue shortcut                         | In-memory activities                    | Preserved; detail lookup methods exist in the activity service.                                        |
| Deletion of rejected local MAs                               | Browser array/localStorage              | Admin-only API soft delete with expected version; legacy rows cannot be deleted.                       |
| Light/dark mode                                              | `pmtTheme` localStorage key             | Theme appearance retained; preference now uses sessionStorage.                                         |
| Where Used analysis-in-progress list                         | `pmtWhereUsedAnalyses` localStorage key | UI behavior retained in sessionStorage; no Snowflake analysis is implemented.                          |
| Grundfos fonts, colors, logo, icons, responsive layout       | Relative `UI_DEV/` paths                | Preserved without moving/renaming assets.                                                              |
| Local browser-created data                                   | `pmtLocal` localStorage key             | No longer normal source. Explicit preview/backup/migration workflow keeps it until separately cleared. |

## Current Risks And Scope Limits

The prior prototype used a trusted-browser role switcher and had no backend authorization or concurrency. Those are replaced locally but still do not provide production identity. The workbook may be a OneDrive online-only or access-controlled file; import must be performed from the file picker or CLI on a machine that can read it. File attachments, enterprise reference lookups, and actual where-used computation remain out of scope.

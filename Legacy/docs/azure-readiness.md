# Azure Readiness

No Azure resource, connection, credential, or infrastructure is created by this implementation.

## Repository Boundary

`ActivityService` and both import services depend on the `ActivityRepository` Protocol in `backend/repository_contract.py`; SQLite SQL and connection configuration are isolated in `backend/sqlite_repository.py`. A future `AzureSqlActivityRepository` should implement the same persistence operations while leaving the browser, `/api/v1` contract, domain validations, and application-service authorization unchanged. No speculative SQL Server code is included.

## SQLite To Azure SQL Considerations

- SQLite `TEXT` ISO UTC timestamps should map to `datetime2` with UTC policy documented; never use local server time.
- SQLite integer booleans map to SQL Server `bit`.
- SQLite `REAL` maps to reviewed `decimal(p,s)` precision/scale for financial and impact values.
- SQLite integer `Version` is the current cross-provider concurrency token. Azure may use `rowversion`, but the API must continue returning ETag and translate it through the repository boundary.
- SQLite text IDs map to a reviewed SQL Server key strategy; do not assume SQLite rowid identity semantics.
- Numbered SQLite SQL files are not Azure SQL migrations. Maintain provider-specific migrations and verify constraints/indexes/transactions independently.
- Use a managed identity for API-to-database access where supported. Keep connection settings in environment configuration and secrets in Azure Key Vault; never expose credentials to browser config.
- Prefer private networking/private endpoints and restrict database ingress to the API workload. Browser traffic reaches only the HTTPS API.

## Decisions Still Needed

Azure subscription/resource ownership, API hosting platform, Azure SQL tier/region, private DNS/network topology, identity tenant/app registrations, Entra role mapping, Key Vault ownership/rotation, database backup/restore objectives, retention/deletion policy, audit retention, monitoring/alerting, deployment pipeline, schema migration approvals, and disaster-recovery targets are unresolved. Add database connection configuration only when a reviewed design supplies it.

Reporting can later consume operational data through governed interfaces; enterprise reference data may later come from Snowflake or another governed source. These integrations must not bypass domain rules or write directly from the browser.

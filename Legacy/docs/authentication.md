# Authentication

## Current Development Mode

The local Demo API accepts only the explicit roles `User`, `PMT Member`, and `Admin`, passed in `X-Development-Role`. The UI role switcher sets that header. The API independently enforces create, edit, prioritization, deletion, lifecycle, and session mutability policy. Demo switching is not production authentication.

Development identity is enabled only when `APP_ENVIRONMENT=Development` and `DEVELOPMENT_AUTH_ENABLED=true`; fresh Demo startup sets those values. Outside Development the header is rejected and protected API routes return 503; health/readiness endpoints remain available. This is a safe failure, not production authentication. Local audit actor values are role labels and must not be interpreted as verified user identities. Demo role switching does not persist or authenticate a real person.

## Future Replacement

Replace the development header mechanism with Microsoft Entra ID authentication at the API boundary. Validate issuer, audience, signature, expiry, and role/group claims server-side. Derive a stable authenticated actor for audit fields. Keep authorization policies in application services and do not trust hidden UI controls. Configure HTTPS, CORS, token lifetimes, local development secrets, and operational logging as separate reviewed deployment decisions. No Entra ID or Azure infrastructure is implemented here.

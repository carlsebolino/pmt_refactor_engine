# Optional Entra ID and Snowflake OAuth plugins

These plugins add Microsoft Entra ID sign-in and token-authenticated Snowflake queries without
changing the basic Flask starter. Both features are switched off by default. A team can use this
repository in one of four modes:

| Mode                        | Entra auth | Permission checks | Snowflake | Result                                                  |
| --------------------------- | ---------- | ----------------- | --------- | ------------------------------------------------------- |
| Flask starter only          | `false`    | `false`           | `false`   | No optional integration is registered.                  |
| Entra authentication        | `true`     | `false`           | `false`   | Adds identity; decorated routes remain closed.          |
| Entra with route protection | `true`     | `true`            | `false`   | Enforces `@permission_required` on decorated views.     |
| Entra plus Snowflake        | `true`     | either            | `true`    | Passes the current user's OAuth token to Snowflake too. |

This is a plug-in boundary under `app/plugins/`. The application factory imports and initializes a
plugin only when its feature flag is true.

## What happens during sign-in

1. A browser visits `/auth/login`.
2. Authlib starts the OpenID Connect authorization-code flow with Microsoft Entra ID.
3. Entra redirects the browser to `/auth/callback` after the user signs in.
4. Authlib validates the response and exposes the verified identity claims.
5. The app builds an `EntraUser`, attaches an `OAuthToken`, and signs in through Flask-Login.
6. Flask stores only the user's identifier in its signed browser session. The raw access token stays
   in the server-side user store and is never returned by `/auth/me`.
7. When Snowflake is enabled, `SnowflakeOAuthClient` takes the token from `current_user` and opens a
   connection with `authenticator="oauth"`.

The sidebar shows the authenticated user's name and email from the existing identity claims. If
email is unavailable, it displays the preferred username when present; that value is not necessarily
an email address. When Entra is disabled or the visitor is signed out, the sidebar says **Not signed
in**; an enabled plugin also offers a sign-in link. Displaying this identity does not protect PMT
routes or map Entra roles to PMT roles. Outside Development, PMT temporarily grants every visitor
Admin access independently of Entra sign-in; restrict deployed access externally until this is replaced.

Permission checks are a separate explicit switch. A route without `@permission_required` is
unaffected. A decorated route fails closed with HTTP 403 while
`ENTRA_PERMISSION_CHECKS_ENABLED=false`; it never becomes public merely because a deployment
setting is absent. When the switch is true, the decorator uses the user's direct and inherited roles
to resolve application permissions.

The default user store is an in-memory implementation intended for local development, a prototype,
or a single process. It is erased on restart and is not shared by multiple Gunicorn workers or App
Service instances. When Entra is enabled with `APP_ENV=production`, application startup therefore
requires `ENTRA_USER_STORE_FACTORY` or a programmatically supplied `ENTRA_USER_STORE`. Do not move
access or refresh tokens into Flask's normal client-side session cookie; that cookie is signed but
not encrypted.

## One-time Entra and Snowflake administration

These steps normally need an Entra administrator and a Snowflake security administrator.

1. Register an application in Microsoft Entra ID.
2. Add `http://127.0.0.1:5001/auth/callback` as a local web redirect URI. Add the exact HTTPS
   callback URL for each deployed environment as well.
3. Create a client secret and place it only in local `.env` or Azure App Service settings.
4. If the app uses Entra app roles, define and assign them to users or groups. Entra normally places
   these values in the `roles` claim.
5. Configure Snowflake External OAuth for Entra ID. The issuer, JSON Web Key discovery URL, and
   audience configured in Snowflake must match the token issued by Entra.
6. Add the delegated Snowflake API scope supplied by your administrators to `ENTRA_SCOPES`. The
   token's audience and role scope must agree with the Snowflake security integration.

The project does not create tenant registrations or Snowflake security integrations automatically;
those are organization-level security decisions. Use the current vendor guides for exact admin
commands:

- [Authlib Flask OAuth client](https://docs.authlib.org/en/latest/oauth2/client/web/flask.html)
- [Microsoft identity platform OpenID Connect](https://learn.microsoft.com/en-us/entra/identity-platform/v2-protocols-oidc)
- [Snowflake External OAuth with Microsoft Entra ID](https://docs.snowflake.com/en/user-guide/oauth-azure)
- [Snowflake external OAuth security integration](https://docs.snowflake.com/en/sql-reference/sql/create-security-integration-oauth-external)

## Enable it locally

The Python packages are already listed in `requirements.txt`. After pulling this feature, refresh
the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

Copy the optional section from `.env.example` into the private `.env` file and fill in values from
your administrators. A minimal Entra-only example looks like this:

```dotenv
ENTRA_AUTH_ENABLED=true
ENTRA_TENANT_ID=your-tenant-id
ENTRA_CLIENT_ID=your-client-id
ENTRA_CLIENT_SECRET=keep-this-private
ENTRA_SCOPES=openid profile email
ENTRA_ROLE_CLAIM=roles
ENTRA_ROLE_HIERARCHY={"Admin":["Developer","Reader"],"Developer":"Reader"}
ENTRA_PERMISSION_CHECKS_ENABLED=false
ENTRA_ROLE_PERMISSIONS={"Reader":"dashboard.view","Developer":["snowflake.query","reports.export"],"Admin":"users.manage"}
SNOWFLAKE_OAUTH_ENABLED=false
```

For Snowflake, also set:

```dotenv
ENTRA_SCOPES=openid profile email api://your-snowflake-resource/your-delegated-scope
SNOWFLAKE_OAUTH_ENABLED=true
SNOWFLAKE_ACCOUNT=your-organization-your-account
SNOWFLAKE_WAREHOUSE=YOUR_WAREHOUSE
SNOWFLAKE_DATABASE=YOUR_DATABASE
SNOWFLAKE_SCHEMA=PUBLIC
```

Keep `SNOWFLAKE_USER` blank to use the current user's email or preferred username. Usually keep
`SNOWFLAKE_ROLE` blank as well, because the approved OAuth scope determines which Snowflake role is
available. Your Snowflake administrator can tell you whether either override is required.

Start the project in the same two terminals used by the base template:

```powershell
npm run dev
```

```powershell
.\.venv\Scripts\Activate.ps1
flask --debug --app main:app run
```

Open <http://127.0.0.1:5001/auth/login>. After sign-in,
<http://127.0.0.1:5001/auth/me> shows safe user details, direct roles, effective roles, resolved
permissions, the permission-check switch, and whether a usable token exists. It never shows the
token itself.

## Configuration reference

| Setting                           | Purpose                                                                      |
| --------------------------------- | ---------------------------------------------------------------------------- |
| `ENTRA_AUTH_ENABLED`              | Registers the Entra plugin when `true`; defaults to `false`.                 |
| `ENTRA_TENANT_ID`                 | Entra tenant used to derive the discovery URL.                               |
| `ENTRA_CLIENT_ID`                 | Application registration's public client identifier.                         |
| `ENTRA_CLIENT_SECRET`             | Private application secret; never commit it.                                 |
| `ENTRA_SERVER_METADATA_URL`       | Optional OpenID Connect discovery URL override.                              |
| `ENTRA_SCOPES`                    | Space-separated OIDC and delegated API scopes.                               |
| `ENTRA_ROLE_CLAIM`                | Claim holding one role string or a list; defaults to `roles`.                |
| `ENTRA_ROLE_HIERARCHY`            | JSON mapping a directly assigned role to one or more inherited roles.        |
| `ENTRA_PERMISSION_CHECKS_ENABLED` | Enforces decorated routes when `true`; requires Entra authentication.        |
| `ENTRA_ROLE_PERMISSIONS`          | JSON mapping each effective role to one permission string or a list.         |
| `ENTRA_REDIRECT_URI`              | Optional exact callback URL, recommended when Azure proxy detection differs. |
| `ENTRA_TOKEN_EXPIRY_SKEW_SECONDS` | Rejects tokens close to expiry; defaults to 60 seconds.                      |
| `ENTRA_USER_STORE_FACTORY`        | Import path for the required shared production user-store factory.           |
| `SNOWFLAKE_OAUTH_ENABLED`         | Registers the Snowflake client; requires Entra authentication.               |
| `SNOWFLAKE_ACCOUNT`               | Required Snowflake account identifier.                                       |
| `SNOWFLAKE_USER`                  | Optional username override; blank uses the signed-in identity.               |
| `SNOWFLAKE_WAREHOUSE`             | Optional default compute warehouse.                                          |
| `SNOWFLAKE_DATABASE`              | Optional default database.                                                   |
| `SNOWFLAKE_SCHEMA`                | Optional default schema.                                                     |
| `SNOWFLAKE_ROLE`                  | Optional role override; leave blank unless administrators require it.        |

If `ENTRA_SERVER_METADATA_URL` is blank, the plugin derives Microsoft's tenant-specific discovery
URL. Enabling a plugin with a missing required setting stops startup with a readable error instead
of failing during a request.

## Provide shared user storage in production

The local `InMemoryUserStore` is deliberately accepted only outside production. Each Gunicorn
worker has separate memory, so using it with two workers would make a user appear signed in on one
request and signed out on another. Restarts and App Service scale-out would also discard tokens.

Create an application-specific adapter that implements the small `UserStore` contract:

```python
class UserStore:
    def get(self, user_id: str): ...
    def save(self, user): ...
    def delete(self, user_id: str): ...
```

Then expose a factory that accepts the Flask application and returns that adapter. For example, an
organization-owned module could contain:

```python
def create_user_store(app):
    return EncryptedRedisUserStore(
        connection_url=app.config["ENTRA_STORE_URL"],
        encryption_key=app.config["ENTRA_STORE_ENCRYPTION_KEY"],
    )
```

The class names above are examples; this starter intentionally does not choose the organization's
database, cache, encryption, or retention implementation. Add its settings through root `config.py`
and `.env.example`, keep real credentials in App Service, and configure the import path:

```dotenv
ENTRA_USER_STORE_FACTORY=company_auth.user_store:create_user_store
```

The module must be part of the deployment and the returned object must provide callable `get`,
`save`, and `delete` methods. Startup stops before serving requests if the factory is absent in
production or returns an invalid object.

## Roles: one value, many values, and inheritance

`ENTRA_ROLE_CLAIM` may contain one string or a list of strings. Duplicate and blank values are
removed. The hierarchy accepts the same two forms:

```dotenv
ENTRA_ROLE_HIERARCHY={"Admin":["Developer","Reader"],"Developer":"Reader"}
```

Here a user directly assigned `Admin` has the effective roles `Admin`, `Developer`, and `Reader`.
The direct roles remain available separately on `current_user.roles`. Cycles such as
`{"Admin":"Reader","Reader":"Admin"}` stop application startup with an error.

Inside a request:

```python
from flask import current_app
from flask_login import current_user

access_control = current_app.extensions["entra_access_control"]
effective_roles = access_control.effective_roles(current_user)
effective_codes = [role.code for role in effective_roles]
permission_codes = [permission.code for permission in access_control.permissions(current_user)]
```

## Protect a route or page

Import the decorator from the Entra plugin and place it directly below the Flask route decorator:

```python
from flask import Blueprint, render_template

from app.plugins.entra_auth.access import permission_required

bp = Blueprint("reports", __name__, url_prefix="/reports")


@bp.get("/")
@permission_required("reports.view")
def index():
    return render_template("reports/index.html")
```

The behavior depends on configuration:

| Situation                                    | Result                                                      |
| -------------------------------------------- | ----------------------------------------------------------- |
| Permission checks are disabled               | The decorated route fails closed with HTTP 403.             |
| Checks enabled, but visitor is not signed in | Flask-Login redirects the visitor to `/auth/login`.         |
| Signed in with every requested permission    | The view runs normally.                                     |
| Signed in without every requested permission | Flask returns HTTP 403 and the friendly access-denied page. |
| Checks enabled while Entra auth is disabled  | Startup stops with a clear configuration error.             |

Multiple permissions require all values by default:

```python
@bp.get("/export")
@permission_required("reports.view", "reports.export")
def export_report():
    ...
```

Use `require_all=False` only when any one permission is sufficient:

```python
@bp.get("/shared")
@permission_required("reports.view", "dashboard.view", require_all=False)
def shared_page():
    ...
```

Only when a route is intentionally public in the base starter, opt into that fallback explicitly:

```python
@bp.get("/public-example")
@permission_required("reports.view", allow_when_disabled=True)
def public_example():
    ...
```

This option should be rare and visible in code review. Do not use it for private data, account
details, administrative actions, or Snowflake queries. For a JSON route, combine `@json_errors`
with `@permission_required`: an anonymous caller receives the shared JSON 401 envelope instead of
an HTML login redirect.

Permissions such as `reports.view` are application capabilities, not Entra or Snowflake roles.
`ENTRA_ROLE_PERMISSIONS` connects the concepts. An `Admin` that inherits `Developer` and `Reader`
receives permissions assigned at all three levels. Unknown roles and permissions grant nothing. An
empty permission list is rejected when the application imports the decorated view, preventing an
accidentally unprotected route.

The decorator is independent of the Snowflake plugin and can protect any HTML page or API route. If
a protected route also queries Snowflake, grant a permission such as `snowflake.query` and keep
Snowflake's own role and object privileges configured as a second security boundary.

## Sign out safely

The header renders a small sign-out form for an authenticated user. It sends `POST /auth/logout`
with a random token bound to the user's Flask session. A missing or incorrect token receives HTTP
400, and `GET /auth/logout` receives HTTP 405. Using POST plus the token prevents another website,
an embedded image, or browser prefetch from silently signing the user out.

Post-login destinations are also restricted to local application paths. Absolute URLs, protocol-
relative paths, backslashes, encoded slash/backslash prefixes, and control characters are ignored;
after sign-in the user returns to the application home page instead.

## Query Snowflake

Keep SQL in a service or adapter rather than a large route handler. Obtain the registered client
inside a Flask application or request context:

```python
from app.plugins.snowflake_oauth import get_snowflake_client


def current_warehouse() -> str | None:
    return get_snowflake_client().fetch_value("select current_warehouse()")


def pump_names(site_code: str) -> list[str]:
    return get_snowflake_client().fetch_values(
        "select name from pumps where site_code = %(site_code)s",
        {"site_code": site_code},
    )
```

Available result helpers are:

| Method         | Return value                              |
| -------------- | ----------------------------------------- |
| `fetch_one`    | One complete row as a tuple, or `None`.   |
| `fetch_all`    | All rows as a list of tuples.             |
| `fetch_value`  | The first column of the first row.        |
| `fetch_values` | The first column from every returned row. |

Pass values separately as query parameters as shown above; never build SQL by joining untrusted
text. Each helper closes its cursor and connection. `connect()` is available for advanced cases,
but its caller must close the returned connection. `connection()` is the safer context manager.

## Test access rules before sharing them

The automated tests cover disabled checks, missing Entra configuration, anonymous redirects, direct
and inherited permissions, all/any matching, and the 403 page. Run the focused tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_permissions.py
```

Add a test for every new protected route, especially when changing a required permission or using
`require_all=False`. The full quality task still runs these tests in pull requests to `dev` and
`main`.

## Azure App Service checklist

- Keep both feature flags `false` until the tenant and Snowflake integration are ready.
- Keep permission checks `false` until role-to-permission mappings have been reviewed, then enable
  them in each environment intentionally.
- Add enabled settings through App Service Configuration for both the staging slot and production.
- Mark environment-specific secrets and callback settings as deployment-slot settings so a slot swap
  does not exchange them.
- Use an exact HTTPS `ENTRA_REDIRECT_URI` in each environment and register every URI in Entra.
- Set `ENTRA_USER_STORE_FACTORY` in both slots before enabling Entra. The factory must return shared
  server-side storage suitable for multiple Gunicorn workers and App Service instances. Store tokens
  encrypted and apply an appropriate retention policy.
- Do not log token mappings, access tokens, refresh tokens, client secrets, or `.env` contents.
- Confirm that the Entra token audience and issuer match the Snowflake security integration before
  diagnosing query permissions.

## Troubleshooting

| Symptom                                      | Check                                                                                          |
| -------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| App stops during startup                     | Read the missing-setting error and compare `.env` with `.env.example`.                         |
| Entra says the redirect URI does not match   | Register the exact callback URL, including scheme, host, port, and path.                       |
| `/auth/me` has no roles                      | Confirm app-role assignment and `ENTRA_ROLE_CLAIM`; groups are not automatically app roles.    |
| A decorated page receives HTTP 403           | Enable reviewed permission mappings, or explicitly mark a genuinely public fallback.           |
| A signed-in user receives HTTP 403           | Compare `/auth/me` with `ENTRA_ROLE_PERMISSIONS` and the decorator's required values.          |
| Production stops and asks for a user store   | Set `ENTRA_USER_STORE_FACTORY` to the shared encrypted store factory.                          |
| Local user becomes signed out after restart  | The development-only in-memory store was cleared; sign in again.                               |
| Snowflake reports invalid audience or issuer | Compare Entra token configuration with the Snowflake External OAuth integration.               |
| Snowflake reports an unauthorized role       | Verify the delegated scope and leave `SNOWFLAKE_ROLE` blank unless the integration permits it. |
| Snowflake client says the token is expired   | Sign in again; the starter does not silently refresh tokens.                                   |

For safety, a token without an expiry is treated as invalid rather than usable forever.

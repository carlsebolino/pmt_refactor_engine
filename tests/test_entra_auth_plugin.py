from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from flask import redirect

import app.plugins.entra_auth as entra_auth_plugin
from app import create_app
from app.plugins.entra_auth.models import EntraUser, OAuthToken, Role
from app.plugins.entra_auth.services import (
    InMemoryUserStore,
    OAuthTokenService,
    OAuthTokenUnavailableError,
    RoleHierarchy,
    normalize_string_values,
)
from config import TestConfig


class EntraTestConfig(TestConfig):
    ENTRA_AUTH_ENABLED = True
    ENTRA_TENANT_ID = "example-tenant"
    ENTRA_CLIENT_ID = "example-client"
    ENTRA_CLIENT_SECRET = "not-a-real-secret"
    ENTRA_ROLE_HIERARCHY = '{"Admin":["Developer","Reader"],"Developer":"Reader"}'
    ENTRA_ROLE_PERMISSIONS = (
        '{"Reader":"dashboard.view","Developer":["reports.export","snowflake.query"]}'
    )


class FakeOAuthClient:
    def authorize_redirect(self, redirect_uri):
        return redirect(f"https://identity.example/authorize?redirect_uri={redirect_uri}")

    def authorize_access_token(self):
        return {
            "access_token": "test-access-token",
            "expires_in": 3600,
            "userinfo": {
                "sub": "user-123",
                "name": "Example User",
                "preferred_username": "user@example.com",
                "roles": ["Admin"],
            },
        }


def create_shared_test_store(_app):
    return InMemoryUserStore()


def test_plugins_are_not_registered_by_default(app, client):
    assert client.get("/auth/login").status_code == 404
    assert "entra_oauth" not in app.extensions
    assert "snowflake_oauth" not in app.extensions


def test_entra_plugin_requires_configuration():
    class MissingEntraConfig(TestConfig):
        ENTRA_AUTH_ENABLED = True

    with pytest.raises(RuntimeError, match="ENTRA_CLIENT_ID"):
        create_app(MissingEntraConfig)


def test_production_entra_requires_a_shared_user_store():
    class ProductionEntraConfig(EntraTestConfig):
        APP_ENV = "production"
        SECRET_KEY = "a-production-only-test-secret"

    with pytest.raises(RuntimeError, match="ENTRA_USER_STORE_FACTORY"):
        create_app(ProductionEntraConfig)


def test_production_entra_loads_a_configured_user_store_factory(monkeypatch):
    imported_references = []

    def import_test_factory(reference):
        imported_references.append(reference)
        return create_shared_test_store

    monkeypatch.setattr(entra_auth_plugin, "import_string", import_test_factory)

    class ProductionEntraConfig(EntraTestConfig):
        APP_ENV = "production"
        SECRET_KEY = "a-production-only-test-secret"
        ENTRA_USER_STORE_FACTORY = "company_auth.user_store:create_user_store"

    app = create_app(ProductionEntraConfig)

    assert isinstance(app.extensions["entra_user_store"], InMemoryUserStore)
    assert imported_references == ["company_auth.user_store:create_user_store"]


def test_entra_callback_attaches_token_and_resolves_roles(monkeypatch):
    app = create_app(EntraTestConfig)
    fake_client = FakeOAuthClient()
    monkeypatch.setattr(app.extensions["entra_oauth"], "create_client", lambda _name: fake_client)
    client = app.test_client()

    login_response = client.get("/auth/login?next=/auth/me")
    assert login_response.status_code == 302
    assert login_response.location.startswith("https://identity.example/authorize")

    callback_response = client.get("/auth/callback")
    assert callback_response.status_code == 302
    assert callback_response.location == "/auth/me"

    response = client.get("/auth/me")
    assert response.status_code == 200
    assert response.get_json() == {
        "id": "user-123",
        "name": "Example User",
        "email": "user@example.com",
        "direct_roles": ["Admin"],
        "effective_roles": ["Admin", "Developer", "Reader"],
        "permissions": ["dashboard.view", "reports.export", "snowflake.query"],
        "permission_checks_enabled": False,
        "oauth_token": {"available": True, "reason": None},
    }

    with app.test_request_context():
        stored_user = app.extensions["entra_user_store"].get("user-123")
        assert stored_user.oauth_token.access_token == "test-access-token"

    assert client.get("/auth/logout").status_code == 405
    assert client.post("/auth/logout").status_code == 400
    assert app.extensions["entra_user_store"].get("user-123") is not None

    with client.session_transaction() as browser_session:
        browser_session["entra_logout_csrf_token"] = "test-logout-token"

    logout_response = client.post(
        "/auth/logout",
        data={"csrf_token": "test-logout-token"},
    )
    assert logout_response.status_code == 302
    assert app.extensions["entra_user_store"].get("user-123") is None


def test_logout_form_uses_a_session_bound_csrf_token(monkeypatch):
    app = create_app(EntraTestConfig)
    fake_client = FakeOAuthClient()
    monkeypatch.setattr(app.extensions["entra_oauth"], "create_client", lambda _name: fake_client)
    client = app.test_client()
    client.get("/auth/callback")

    page = client.get("/")

    with client.session_transaction() as browser_session:
        csrf_token = browser_session["entra_logout_csrf_token"]
    assert csrf_token.encode() in page.data
    assert b'method="post"' in page.data


def test_sidebar_displays_authenticated_identity_and_clears_after_logout(monkeypatch):
    app = create_app(EntraTestConfig)
    monkeypatch.setattr(
        app.extensions["entra_oauth"], "create_client", lambda _name: FakeOAuthClient()
    )
    client = app.test_client()

    anonymous = client.get("/pmt/")
    assert b"Not signed in" in anonymous.data
    assert b'href="/auth/login"' in anonymous.data
    assert b"Example User" not in anonymous.data

    client.get("/auth/callback")
    signed_in = client.get("/pmt/")
    assert b"Example User" in signed_in.data
    assert b"user@example.com" in signed_in.data
    assert b"test-access-token" not in signed_in.data
    assert b"Not signed in" not in signed_in.data

    with client.session_transaction() as browser_session:
        csrf_token = browser_session["entra_logout_csrf_token"]
    assert client.post("/auth/logout", data={"csrf_token": csrf_token}).status_code == 302
    signed_out = client.get("/pmt/")
    assert b"Not signed in" in signed_out.data
    assert b"Example User" not in signed_out.data
    assert b"user@example.com" not in signed_out.data


def test_sidebar_escapes_identity_and_falls_back_to_preferred_username():
    app = create_app(EntraTestConfig)
    app.extensions["entra_user_store"].save(
        EntraUser(
            id="user-123",
            full_name="<Example User>",
            email="",
            preferred_username="preferred@example.com",
        )
    )
    client = app.test_client()
    with client.session_transaction() as browser_session:
        browser_session["_user_id"] = "user-123"
        browser_session["_fresh"] = True

    page = client.get("/pmt/")
    assert b"&lt;Example User&gt;" in page.data
    assert b"preferred@example.com" in page.data


def test_pmt_create_uses_authenticated_entra_identity():
    app = create_app(EntraTestConfig)
    app.extensions["entra_user_store"].save(
        EntraUser(id="user-123", full_name="Example User", email="user@example.com")
    )
    client = app.test_client()
    data = {
        "title": "Entra activity",
        "description": "Test description",
        "complexity": "Simple",
        "purpose1": "Quality",
        "purpose2": "Quality improvement",
        "function": "PD",
        "scope": "Test scope",
        "requestedDate": "2027-01-01",
        "initiator": "Impersonated User",
        "driver": "Impersonated User",
    }
    assert client.post("/pmt/activities/create", data=data).status_code == 422
    with client.session_transaction() as browser_session:
        browser_session["_user_id"] = "user-123"
        browser_session["_fresh"] = True
    page = client.get("/pmt/activities/create")
    assert page.data.count(b'value="Example User"') >= 2
    data["businessCase"] = (BytesIO(b"private content"), "file.txt")
    assert client.post("/pmt/activities/create", data=data).status_code == 302
    activity = app.extensions["pmt_service"].list(title="Entra activity")[0]
    assert activity.activity_initiator == activity.activity_driver == "Example User"
    attachment_url = f"/pmt/activities/{activity.id}/attachment"
    assert client.get(attachment_url).data == b"private content"
    assert app.test_client().get(attachment_url).status_code == 401
    restored = asdict(activity)
    restored["id"] = "MA-FORGED"
    restored["activity_initiator"] = "Impersonated User"
    sync_url = "/pmt/api/local-activities"
    assert app.test_client().post(sync_url, json={"activities": [restored]}).status_code == 401
    response = client.post(sync_url, json={"activities": [restored]})
    assert response.get_json()["created"] == []
    assert app.extensions["pmt_service"].get("MA-FORGED") is None


def test_anonymous_identity_endpoint_returns_json_401():
    app = create_app(EntraTestConfig)

    response = app.test_client().get("/auth/me")

    assert response.status_code == 401
    assert response.is_json
    assert response.get_json()["error"]["message"] == "Authentication is required."


@pytest.mark.parametrize(
    "unsafe_next_url",
    [
        "https://attacker.example/path",
        "//attacker.example/path",
        "/\\attacker.example/path",
        "/%5Cattacker.example/path",
        "/%2Fattacker.example/path",
        "/safe\nLocation: https://attacker.example",
    ],
)
def test_login_rejects_unsafe_post_login_destinations(monkeypatch, unsafe_next_url):
    app = create_app(EntraTestConfig)
    monkeypatch.setattr(
        app.extensions["entra_oauth"],
        "create_client",
        lambda _name: FakeOAuthClient(),
    )
    client = app.test_client()

    client.get("/auth/login", query_string={"next": unsafe_next_url})

    with client.session_transaction() as browser_session:
        assert "entra_next_url" not in browser_session


def test_callback_rejects_missing_verified_user_information(monkeypatch):
    app = create_app(EntraTestConfig)

    class MissingUserInfoClient(FakeOAuthClient):
        def authorize_access_token(self):
            return {"access_token": "test-access-token", "expires_in": 3600}

    monkeypatch.setattr(
        app.extensions["entra_oauth"],
        "create_client",
        lambda _name: MissingUserInfoClient(),
    )

    assert app.test_client().get("/auth/callback").status_code == 400


@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        ("Reader", ("Reader",)),
        (["Reader", "Admin", "Reader"], ("Admin", "Reader")),
        (["Reader", 123], ("Reader",)),
        (None, ()),
    ],
)
def test_role_claim_accepts_single_or_multiple_values(claim, expected):
    assert normalize_string_values(claim) == expected


def test_role_hierarchy_rejects_cycles():
    with pytest.raises(ValueError, match="cycle"):
        RoleHierarchy('{"Admin":"Reader","Reader":"Admin"}')


def test_token_service_accepts_valid_token_and_rejects_expired_token():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    user = EntraUser(
        id="user-123",
        full_name="Example User",
        email="user@example.com",
        roles=(Role("Reader"),),
        oauth_token=OAuthToken(
            access_token="test-token",
            expires_at=now + timedelta(minutes=5),
        ),
    )
    token_service = OAuthTokenService(expiry_skew_seconds=60)

    assert token_service.access_token(user, now=now) == "test-token"

    user.oauth_token.expires_at = now
    with pytest.raises(OAuthTokenUnavailableError, match="expired"):
        token_service.access_token(user, now=now)

    user.oauth_token.expires_at = None
    with pytest.raises(OAuthTokenUnavailableError, match="invalid"):
        token_service.access_token(user, now=now)

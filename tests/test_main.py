import json

import pytest

from app import create_app
from app.vite import vite_asset, vite_styles
from config import Config
from main import app as entrypoint_app


def test_index_page(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Manage maintenance activities" in response.data
    assert b"Not signed in" in response.data
    assert b"User Usersen" not in response.data
    assert b"user@grundfos.com" not in response.data


def test_main_module_exposes_the_app_service_entrypoint():
    assert entrypoint_app.name == "app"
    assert entrypoint_app.test_client().get("/health").status_code == 200


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_not_found_page(client):
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert b"That page is not here" in response.data


def test_production_vite_manifest(app, tmp_path):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "src/main.js": {
                    "file": "assets/main-abc123.js",
                    "css": ["assets/main-abc123.css"],
                }
            }
        ),
        encoding="utf-8",
    )
    app.config.update(
        VITE_DEV_SERVER_URL=None,
        VITE_MANIFEST_PATH=str(manifest_path),
    )

    with app.test_request_context():
        assert vite_asset("src/main.js") == "/static/dist/assets/main-abc123.js"
        assert vite_styles("src/main.js") == ["/static/dist/assets/main-abc123.css"]


def test_missing_vite_manifest_has_helpful_error(app, tmp_path):
    app.config.update(
        VITE_DEV_SERVER_URL=None,
        VITE_MANIFEST_PATH=str(tmp_path / "missing.json"),
    )

    with app.test_request_context(), pytest.raises(RuntimeError, match="Vite assets are missing"):
        vite_asset("src/main.js")


def test_unknown_vite_entry_has_helpful_error(app, tmp_path):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text("{}", encoding="utf-8")
    app.config.update(VITE_DEV_SERVER_URL=None, VITE_MANIFEST_PATH=str(manifest_path))

    with app.test_request_context(), pytest.raises(RuntimeError, match="was not found"):
        vite_styles("missing.js")


def test_production_requires_a_real_secret():
    class UnsafeProductionConfig(Config):
        APP_ENV = "production"
        SECRET_KEY = "change-me-before-production"

    with pytest.raises(RuntimeError, match="Set SECRET_KEY"):
        create_app(UnsafeProductionConfig)

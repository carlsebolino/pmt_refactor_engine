"""Dependency-free HTTP adapter and static frontend host for local PMT development."""
from __future__ import annotations

import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from .domain import ACTIVITY_STATUSES, FUNCTIONS, LIFECYCLE_STAGES, PRIORITY_STATUSES, PURPOSES
from .import_services import LocalStorageMigrationService
from .mutability_policy import MaintenanceActivityMutabilityPolicy
from .repository_contract import ActivityRepository
from .services import ActivityService, ApiError
from .sqlite_repository import ROOT, SqliteActivityRepository

API_PREFIX = "/api/v1"
if os.environ.get("APP_DATA_MODE", "sqlite").lower() != "sqlite":
    raise RuntimeError("The local backend currently supports only APP_DATA_MODE=sqlite.")
APP_MODE = os.environ.get("APP_MODE", "api").lower()
if APP_MODE not in {"api", "demo"}:
    raise RuntimeError("APP_MODE must be 'api' or 'demo'.")
DEMO_MODE = APP_MODE == "demo"
DEV_AUTH = os.environ.get("APP_ENVIRONMENT", "Development").lower() == "development" and os.environ.get("DEVELOPMENT_AUTH_ENABLED", "true").lower() == "true"
ROLE_NAMES = {"User", "PMT Member", "Admin"}
repository: ActivityRepository = SqliteActivityRepository()
activity_service = ActivityService(repository, MaintenanceActivityMutabilityPolicy(APP_MODE))
local_storage_migration_service = LocalStorageMigrationService(repository)


def json_response(handler: BaseHTTPRequestHandler, status: int, body: Any, headers: dict[str, str] | None = None, content_type: str = "application/json; charset=utf-8") -> None:
    payload = json.dumps(body, ensure_ascii=False, default=str).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(payload)))
    handler.send_header("Cache-Control", "no-store")
    for name, value in (headers or {}).items():
        handler.send_header(name, value)
    handler.end_headers()
    handler.wfile.write(payload)


class PmtHandler(BaseHTTPRequestHandler):
    server_version = "PMTLocalAPI/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def end_headers(self) -> None:
        origin = self.headers.get("Origin", "")
        allowed_origins = {"http://localhost:8080", "http://127.0.0.1:8080", "http://localhost:8765", "http://127.0.0.1:8765", "http://localhost:5000", "http://127.0.0.1:5000"}
        if origin in allowed_origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, If-Match, X-Development-Role, X-Correlation-Id")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.end_headers()

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 35_000_000:
            raise ApiError(413, "Request too large", "Request body exceeds the local API limit.")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ApiError(400, "Invalid JSON", "Request body must contain valid JSON.") from error
        if not isinstance(body, dict):
            raise ApiError(400, "Invalid JSON", "Request body must be a JSON object.")
        return body

    def _identity(self) -> str:
        if not DEV_AUTH:
            raise ApiError(503, "Authentication unavailable", "Development authentication is disabled; configure the production identity provider before enabling operational access.")
        role = self.headers.get("X-Development-Role", "User")
        if role not in ROLE_NAMES:
            raise ApiError(400, "Invalid development identity", "X-Development-Role must be User, PMT Member or Admin.")
        return role

    def _version(self, body: dict[str, Any] | None = None) -> int | None:
        raw = self.headers.get("If-Match")
        if raw:
            try:
                return int(raw.strip().strip('"'))
            except ValueError as error:
                raise ApiError(400, "Invalid version", "If-Match must contain an integer version.") from error
        value = (body or {}).get("version")
        try:
            return int(value) if value is not None else None
        except (ValueError, TypeError) as error:
            raise ApiError(400, "Invalid version", "Version must be an integer.") from error

    def _send_problem(self, error: ApiError) -> None:
        import uuid
        correlation = self.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        problem: dict[str, Any] = {
            "type": f"https://example.invalid/problems/{re.sub(r'[^a-z0-9]+', '-', error.title.lower()).strip('-')}",
            "title": error.title,
            "status": error.status,
            "detail": error.detail,
            "instance": urlsplit(self.path).path,
            "correlationId": correlation,
        }
        if error.errors:
            problem["errors"] = error.errors
        json_response(self, error.status, problem, {"X-Correlation-Id": correlation}, "application/problem+json; charset=utf-8")

    def _respond_activity(self, activity: dict[str, Any], status: int = 200) -> None:
        json_response(self, status, activity, {"ETag": f'"{activity["version"]}"'})

    def _internal_error(self, method: str, error: Exception) -> None:
        print(f"API {method} failure: {error}", file=sys.stderr)
        self._send_problem(ApiError(500, "Internal Server Error", "The API could not complete the request."))

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/health":
            json_response(self, 200, {"status": "healthy"})
            return
        if path == "/ready":
            health = repository.health()
            ready = health["integrity"] == "ok" and health["foreignKeyErrors"] == 0
            json_response(self, 200 if ready else 503, {"status": "ready" if ready else "not-ready", "mode": APP_MODE, **health})
            return
        if path == "/runtime-config.js":
            content = f"window.PMT_API_BASE_URL = {json.dumps(os.environ.get('API_BASE_URL', '/api/v1'))};".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        if not path.startswith(API_PREFIX):
            self._static(path)
            return
        try:
            role = self._identity()
            parsed = urlsplit(self.path)
            query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
            relative = parsed.path[len(API_PREFIX):].strip("/").split("/")
            if relative == ["demo-session"]:
                if not DEMO_MODE:
                    raise ApiError(404, "Endpoint not found", "Demo session metadata is available only in Demo mode.")
                _, activity_count = repository.list({"page": "1", "pageSize": "1"})
                json_response(self, 200, {
                    "mode": "demo",
                    "sessionId": os.environ.get("DEMO_SESSION_ID", ""),
                    "startedAtUtc": os.environ.get("DEMO_SESSION_STARTED_AT_UTC", ""),
                    "baselineCreatedAtUtc": os.environ.get("DEMO_BASELINE_CREATED_AT_UTC", ""),
                    "baselineActivityCount": int(os.environ.get("DEMO_BASELINE_ACTIVITY_COUNT", "0")),
                    "currentActivityCount": activity_count,
                    "databaseResetOnNextDemoStart": True,
                })
            elif relative == ["maintenance-activities"]:
                items, total = repository.list(query)
                page = max(1, int(query.get("page", "1")))
                page_size = min(200, max(1, int(query.get("pageSize", "50"))))
                json_response(self, 200, {"items": items, "total": total, "page": page, "pageSize": page_size})
            elif len(relative) == 2 and relative[0] == "maintenance-activities":
                activity = repository.get(unquote(relative[1]))
                if activity is None:
                    raise ApiError(404, "Activity not found", "No active maintenance activity has this ID.")
                self._respond_activity(activity)
            elif len(relative) == 3 and relative[0] == "maintenance-activities" and relative[2] == "history":
                activity_id = unquote(relative[1])
                if repository.get(activity_id) is None:
                    raise ApiError(404, "Activity not found", "No active maintenance activity has this ID.")
                json_response(self, 200, repository.history(activity_id))
            elif len(relative) == 3 and relative[0] == "maintenance-activities" and relative[2] == "attachments":
                activity_id = unquote(relative[1])
                if repository.get(activity_id) is None:
                    raise ApiError(404, "Activity not found", "No active maintenance activity has this ID.")
                json_response(self, 200, repository.attachments(activity_id))
            elif relative == ["reference-data", "purposes"]:
                json_response(self, 200, [{"level1": first, "level2": second} for first, options in PURPOSES.items() for second in options])
            elif relative == ["reference-data", "lifecycle-stages"]:
                names = ["Ideation / Preparation", "Prioritization", "Detailing", "Implementation", "Completed"]
                json_response(self, 200, [{"id": stage, "name": name} for stage, name in zip(LIFECYCLE_STAGES, names)])
            elif relative == ["reference-data", "functions"]:
                json_response(self, 200, FUNCTIONS)
            elif relative == ["reference-data", "complexities"]:
                json_response(self, 200, ["Simple", "Complex", "Project"])
            elif relative == ["reference-data", "capex-owners"]:
                json_response(self, 200, ["IND", "CBS", "DBS", "WU", "Group Purchasing", "Group Components"])
            elif relative == ["reference-data", "priority-statuses"]:
                json_response(self, 200, PRIORITY_STATUSES)
            elif relative == ["reference-data", "activity-statuses"]:
                json_response(self, 200, ACTIVITY_STATUSES)
            elif relative == ["reference-data", "pmts"]:
                json_response(self, 200, [])
            elif len(relative) == 2 and relative[0] == "imports":
                result = repository.get_import(int(relative[1]))
                if result is None:
                    raise ApiError(404, "Import not found", "No import job has this ID.")
                json_response(self, 200, result)
            elif len(relative) == 2 and relative[0] == "migrations":
                result = local_storage_migration_service.get_status(unquote(relative[1]))
                if result is None:
                    raise ApiError(404, "Migration not found", "No local-storage migration has this ID.")
                json_response(self, 200, result)
            else:
                raise ApiError(404, "Endpoint not found", "The requested API endpoint does not exist.")
        except (ApiError, ValueError) as error:
            self._send_problem(error if isinstance(error, ApiError) else ApiError(400, "Invalid request", str(error)))
        except Exception as error:
            self._internal_error("GET", error)

    def do_POST(self) -> None:
        try:
            path = urlsplit(self.path).path
            if not path.startswith(API_PREFIX):
                raise ApiError(404, "Endpoint not found", "The requested API endpoint does not exist.")
            role = self._identity()
            body = self._body()
            relative = path[len(API_PREFIX):].strip("/").split("/")
            if relative == ["maintenance-activities"]:
                self._respond_activity(activity_service.create(body, role), 201)
            elif len(relative) == 3 and relative[0] == "maintenance-activities" and relative[2] == "lifecycle-transitions":
                activity = activity_service.transition(unquote(relative[1]), str(body.get("targetLifecycle", "")), self._version(body), role)
                self._respond_activity(activity)
            elif len(relative) == 3 and relative[0] == "maintenance-activities" and relative[2] == "priority-decisions":
                activity = activity_service.priority_decision(unquote(relative[1]), str(body.get("decision", "")), self._version(body), role, str(body.get("comment", "")))
                self._respond_activity(activity)
            elif relative == ["migrations", "local-storage"]:
                json_response(self, 200, local_storage_migration_service.migrate(body, role))
            elif len(relative) == 3 and relative[0] == "maintenance-activities" and relative[2] == "attachments":
                activity_id = unquote(relative[1])
                current = repository.get(activity_id)
                if current is None:
                    raise ApiError(404, "Activity not found", "No active maintenance activity has this ID.")
                activity_service.require_edit_permission(current, role)
                version = activity_service.require_version(self._version(body))
                metadata = body.get("metadata", body)
                if not metadata.get("fileName"):
                    raise ApiError(400, "Validation failed", "Attachment filename is required.", {"fileName": ["File name is required."]})
                attachment = repository.add_attachment(activity_id, metadata, role, version)
                if attachment is None:
                    activity_service._raise_conflict(activity_id)
                json_response(self, 201, attachment, {"ETag": f'"{attachment["version"]}"'})
            else:
                raise ApiError(404, "Endpoint not found", "The requested API endpoint does not exist.")
        except ApiError as error:
            self._send_problem(error)
        except (ValueError, KeyError) as error:
            self._send_problem(ApiError(400, "Invalid request", str(error)))
        except Exception as error:
            self._internal_error("POST", error)

    def do_PATCH(self) -> None:
        try:
            role = self._identity()
            path = urlsplit(self.path).path
            relative = path[len(API_PREFIX):].strip("/").split("/")
            if len(relative) != 2 or relative[0] != "maintenance-activities":
                raise ApiError(404, "Endpoint not found", "The requested API endpoint does not exist.")
            body = self._body()
            activity = activity_service.update(unquote(relative[1]), body, self._version(body), role)
            self._respond_activity(activity)
        except ApiError as error:
            self._send_problem(error)
        except Exception as error:
            self._internal_error("PATCH", error)

    def do_DELETE(self) -> None:
        try:
            role = self._identity()
            path = urlsplit(self.path).path
            relative = path[len(API_PREFIX):].strip("/").split("/")
            if len(relative) == 2 and relative[0] == "maintenance-activities":
                activity_service.delete(unquote(relative[1]), self._version(), role)
                self.send_response(204)
                self.end_headers()
            elif len(relative) == 4 and relative[0] == "maintenance-activities" and relative[2] == "attachments":
                activity_id = unquote(relative[1])
                activity = activity_service._current(activity_id)
                activity_service.require_edit_permission(activity, role)
                version = activity_service.require_version(self._version())
                exists, removed = repository.remove_attachment(activity_id, unquote(relative[3]), version, role)
                if not exists:
                    raise ApiError(404, "Attachment not found", "No attachment with this ID exists for the activity.")
                if not removed:
                    activity_service._raise_conflict(activity_id)
                self.send_response(204)
                self.send_header("ETag", f'"{version + 1}"')
                self.end_headers()
            else:
                raise ApiError(404, "Endpoint not found", "The requested API endpoint does not exist.")
        except ApiError as error:
            self._send_problem(error)
        except Exception as error:
            self._internal_error("DELETE", error)

    def _static(self, path: str) -> None:
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/pmt_activity_management_white_logo_dark_mode.html")
            self.end_headers()
            return
        relative = unquote(path.lstrip("/"))
        if relative not in {"index.html", "pmt_activity_management_white_logo_dark_mode.html"} and not relative.startswith(("UI_DEV/", "src/")):
            self.send_error(404)
            return
        target = (ROOT / relative).resolve()
        allowed_roots = (ROOT / "UI_DEV", ROOT / "src")
        allowed_files = {ROOT / "index.html", ROOT / "pmt_activity_management_white_logo_dark_mode.html"}
        if target not in allowed_files and not any(target.is_relative_to(directory) for directory in allowed_roots):
            self.send_error(404)
            return
        if not target.is_file():
            self.send_error(404)
            return
        try:
            content = target.read_bytes()
        except OSError:
            self.send_error(403, "This local file is not available to the web application.")
            return
        suffix = target.suffix.lower()
        content_type = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".json": "application/json"}.get(suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    if APP_MODE != "demo" or os.environ.get("PMT_DEMO_LOCK_PID") != str(os.getpid()):
        raise RuntimeError("Start PMT with scripts/start_demo.py (fresh reset) or scripts/resume_demo.py (resume without reset).")
    expected_session = ROOT / "data" / "session" / "pmt-demo-session.db"
    configured_session = Path(os.environ.get("SQLITE_DATABASE_PATH", "")).resolve()
    if configured_session != expected_session.resolve():
        raise RuntimeError("Demo mode must connect only to data/session/pmt-demo-session.db.")
    host = os.environ.get("API_HOST", "127.0.0.1")
    port = int(os.environ.get("API_PORT", "5000"))
    http_server = ThreadingHTTPServer((host, port), PmtHandler)
    http_server.daemon_threads = True
    print(f"PMT local API listening at http://{host}:{port}; environment={os.environ.get('APP_ENVIRONMENT', 'Development')}; dev-auth={'enabled' if DEV_AUTH else 'disabled'}")
    print(f"SQLite database: {repository.path}")
    try:
        http_server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping PMT local API.")
    finally:
        http_server.server_close()


if __name__ == "__main__":
    main()

from __future__ import annotations

import base64
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
from xml.sax.saxutils import escape

_TEST_DATA = tempfile.TemporaryDirectory(prefix="pmt-api-tests-")
os.environ["SQLITE_DATABASE_PATH"] = str(Path(_TEST_DATA.name) / "test.db")
os.environ["APP_MODE"] = "demo"
os.environ["DEMO_SESSION_ID"] = "test-demo-session"
os.environ["DEMO_BASELINE_ACTIVITY_COUNT"] = "1"
os.environ["APP_MODE"] = "demo"

from backend import server


def valid_activity(activity_id: str) -> dict:
    return {
        "id": activity_id, "title": "Test activity", "description": "A sufficiently clear description.",
        "complexity": "Simple", "lifecycle": "IL1", "priority": "Backlog", "activityStatus": "Not started",
        "purpose1": "Quality", "purpose2": "Red alert", "function": "PD", "scope": "PN-1001, PN-1002",
        "pctm": 5, "revenue": 1000, "capex": 0, "opex": 0, "capexOwner": "IND",
        "initiator": "Test user", "driver": "Test driver", "requestedDate": "2027-01-01",
        "plannedStart": "2027-02-01", "plannedCompletion": "2027-03-01", "functions": ["PD"],
        "divisions": ["DBS"], "pmts": ["PMT A"], "productLines": ["Line A"], "peopleRoles": "Engineer",
    }


def tiny_xlsx(activity_id: str = "LEGACY-TEST-1", lifecycle: str = "IL1") -> bytes:
    headers = ["ID", "Title", "Lifecycle Phase", "Part Numbers", "Activity type lvl1", "Activity type lvl2", "Initiating Function", "Completion Date Requested", "Completion Date Committed", "Finance Approved"]
    values = [activity_id, "Legacy sample", lifecycle, "PN-77, PN-78", "Product", "Technical cost-out", "Division", "2027-01-01", "2027-06-01", "Approved"]
    def row_xml(number: int, items: list[str]) -> str:
        cells = []
        for column, item in enumerate(items):
            value = "" if item is None else escape(str(item))
            letter = chr(ord("A") + column)
            cells.append(f'<c r="{letter}{number}" t="inlineStr"><is><t>{value}</t></is></c>')
        return f'<row r="{number}">{"".join(cells)}</row>'
    content_types = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
    workbook = '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Activities" sheetId="1" r:id="rId1"/></sheets></workbook>'
    rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    sheet = f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{row_xml(1, headers)}{row_xml(2, values)}</sheetData></worksheet>'
    from io import BytesIO
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", rels)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return output.getvalue()


class ApiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), server.PmtHandler)
        cls.base = f"http://127.0.0.1:{cls.http.server_port}/api/v1"
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join()
        _TEST_DATA.cleanup()

    def request(self, method: str, path: str, body: dict | None = None, role: str = "User", version: int | None = None):
        headers = {"X-Development-Role": role}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if version is not None:
            headers["If-Match"] = f'"{version}"'
        data = json.dumps(body).encode() if body is not None else None
        base = self.base.removesuffix("/api/v1") if path in ("/health", "/ready") or path.startswith(("/data/", "/SAM_", "/UI_DEV/")) else self.base
        request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request) as response:
                content = response.read()
                return response.status, json.loads(content) if content else None, response.headers
        except urllib.error.HTTPError as error:
            content = error.read()
            try:
                body = json.loads(content) if content else None
            except json.JSONDecodeError:
                body = {"text": content.decode("utf-8", errors="replace")}
            return error.code, body, error.headers

    def create(self, activity_id: str, role: str = "User"):
        status, body, _ = self.request("POST", "/maintenance-activities", valid_activity(activity_id), role)
        self.assertEqual(status, 201, body)
        self.assertEqual(body["version"], 1)
        return body

    def test_create_related_records_filters_and_pagination(self):
        created = self.create("TEST-CRUD-1")
        self.assertEqual(created["productNumbers"], ["PN-1001", "PN-1002"])
        status, body, _ = self.request("GET", "/maintenance-activities?search=TEST-CRUD-1&lifecycle=IL1&page=1&pageSize=10")
        self.assertEqual(status, 200)
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["items"][0]["id"], created["id"])

    def test_create_rehydrate_enrich_and_mature_preserves_zero_and_relations(self):
        created = self.create("TEST-REHYDRATE-1")
        status, loaded, _ = self.request("GET", f"/maintenance-activities/{created['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(loaded["capex"], 0)
        self.assertEqual(loaded["opex"], 0)
        self.assertEqual(loaded["functions"], ["PD"])
        self.assertEqual(loaded["divisions"], ["DBS"])
        self.assertEqual(loaded["pmts"], ["PMT A"])
        self.assertEqual(loaded["productLines"], ["Line A"])
        status, enriched, _ = self.request("PATCH", f"/maintenance-activities/{created['id']}", {"pctm": 0, "capex": 0}, role="PMT Member", version=1)
        self.assertEqual(status, 200, enriched)
        self.assertEqual(enriched["version"], 2)
        status, stage2, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL2"}, role="PMT Member", version=2)
        self.assertEqual(status, 200, stage2)
        self.assertEqual(stage2["lifecycle"], "IL2")
        self.assertEqual(stage2["pctm"], 0)
        self.assertEqual(stage2["functions"], ["PD"])

    def test_patch_optimistic_concurrency_and_permissions(self):
        created = self.create("TEST-PATCH-1")
        status, updated, _ = self.request("PATCH", f"/maintenance-activities/{created['id']}", {"description": "Updated"}, role="PMT Member", version=1)
        self.assertEqual(status, 200)
        self.assertEqual(updated["version"], 2)
        status, problem, _ = self.request("PATCH", f"/maintenance-activities/{created['id']}", {"description": "Stale"}, role="Admin", version=1)
        self.assertEqual(status, 409)
        self.assertEqual(problem["title"], "Concurrency conflict")
        status, problem, _ = self.request("PATCH", f"/maintenance-activities/{created['id']}", {"description": "Denied"}, role="User", version=2)
        self.assertEqual(status, 403)

    def test_lifecycle_and_priority_business_rules_and_history(self):
        created = self.create("TEST-LIFE-1")
        status, stage2, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL2"}, role="PMT Member", version=1)
        self.assertEqual(status, 200, stage2)
        self.assertEqual(stage2["lifecycle"], "IL2")
        status, problem, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL3"}, role="PMT Member", version=2)
        self.assertEqual(status, 403)
        status, prioritized, _ = self.request("POST", f"/maintenance-activities/{created['id']}/priority-decisions", {"decision": "Prioritized"}, role="Admin", version=2)
        self.assertEqual(status, 200, prioritized)
        self.assertEqual(prioritized["lifecycle"], "IL2")
        self.assertEqual(prioritized["priority"], "Prioritized")
        status, stage3, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL3"}, role="Admin", version=3)
        self.assertEqual(status, 200, stage3)
        status, history, _ = self.request("GET", f"/maintenance-activities/{created['id']}/history")
        self.assertEqual(status, 200)
        self.assertEqual(len(history["lifecycle"]), 3)
        self.assertEqual(len(history["priority"]), 1)

    def test_priority_requires_mandatory_stage_two_fields(self):
        activity = valid_activity("TEST-REQ-1")
        activity["driver"] = ""
        activity["plannedStart"] = ""
        status, created, _ = self.request("POST", "/maintenance-activities", activity)
        self.assertEqual(status, 201, created)
        status, stage2, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL2"}, role="PMT Member", version=1)
        self.assertEqual(status, 200)
        status, problem, _ = self.request("POST", f"/maintenance-activities/{created['id']}/priority-decisions", {"decision": "Prioritized"}, role="Admin", version=2)
        self.assertEqual(status, 400)
        self.assertIn("driver", problem["errors"])
        self.assertIn("plannedStart", problem["errors"])

    def test_patch_preserves_prior_phase_requirements_and_single_responsible_pmt(self):
        created = self.create("TEST-PRESERVE-REQUIREMENTS-1")
        status, stage2, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL2"}, role="PMT Member", version=1)
        self.assertEqual(status, 200)
        status, problem, _ = self.request("PATCH", f"/maintenance-activities/{created['id']}", {"purpose1": ""}, role="PMT Member", version=2)
        self.assertEqual(status, 400)
        self.assertIn("purpose1", problem["errors"])
        status, problem, _ = self.request("PATCH", f"/maintenance-activities/{created['id']}", {"pmts": ["PMT A", "PMT B"]}, role="PMT Member", version=2)
        self.assertEqual(status, 400)
        self.assertIn("pmts", problem["errors"])

    def test_invalid_classification_transition_and_missing_concurrency_token(self):
        invalid = valid_activity("TEST-CLASSIFICATION-1")
        invalid["purpose2"] = "Technical"
        status, problem, _ = self.request("POST", "/maintenance-activities", invalid)
        self.assertEqual(status, 400)
        self.assertIn("purpose2", problem["errors"])
        activity = valid_activity("TEST-VERSION-1")
        activity["lifecycle"] = "IL4"
        activity["priority"] = "Rejected"
        status, created, _ = self.request("POST", "/maintenance-activities", activity)
        self.assertEqual(status, 201)
        self.assertEqual(created["lifecycle"], "IL1")
        self.assertEqual(created["priority"], "Backlog")
        status, problem, _ = self.request("PATCH", f"/maintenance-activities/{created['id']}", {"description": "No token"}, role="PMT Member")
        self.assertEqual(status, 428)
        status, problem, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL3"}, role="PMT Member", version=1)
        self.assertEqual(status, 400)

    def test_mutability_policy_is_central_and_production_defaults_safe(self):
        from backend.mutability_policy import MaintenanceActivityMutabilityPolicy
        imported = {"legacy": True, "lifecycle": "IL2", "priority": "Rejected"}
        demo = MaintenanceActivityMutabilityPolicy("demo")
        production = MaintenanceActivityMutabilityPolicy("api")
        self.assertTrue(demo.can_edit(imported, "PMT Member"))
        self.assertFalse(demo.can_transition(imported, "PMT Member", "IL3"))
        self.assertTrue(demo.can_transition(imported, "Admin", "IL3"))
        self.assertTrue(demo.can_prioritize(imported, "Admin"))
        self.assertTrue(demo.can_delete(imported, "Admin"))
        self.assertFalse(production.can_edit(imported, "PMT Member"))
        self.assertFalse(production.can_prioritize(imported, "Admin"))
        self.assertFalse(production.can_delete(imported, "Admin"))

    def test_baseline_session_is_immutable_resumable_and_resets(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from backend.demo_sessions import build_baseline, prepare_fresh_session, resume_session, sha256_file
        from backend.mutability_policy import MaintenanceActivityMutabilityPolicy
        from backend.services import ActivityService
        from backend.sqlite_repository import SqliteActivityRepository

        with tempfile.TemporaryDirectory(prefix="pmt-demo-session-test-") as temporary:
            root = Path(temporary)
            source = root / "source.xlsx"
            source.write_bytes(tiny_xlsx())
            source_hash = sha256_file(source)
            baseline_path = root / "baseline" / "pmt-demo-baseline.db"
            manifest = build_baseline(source, baseline_path)
            baseline_hash = sha256_file(baseline_path)
            reused_manifest = build_baseline(source, baseline_path)
            self.assertEqual(reused_manifest["baselineSha256"], baseline_hash)
            self.assertFalse(baseline_path.stat().st_mode & 0o200)
            replace = os.replace
            def deny_baseline_replace(source_path, target_path):
                if Path(target_path) == baseline_path:
                    raise PermissionError("Baseline replacement denied")
                return replace(source_path, target_path)
            with patch("backend.demo_sessions.os.replace", side_effect=deny_baseline_replace):
                with self.assertRaises(PermissionError):
                    build_baseline(source, baseline_path, force=True)
            self.assertEqual(sha256_file(baseline_path), baseline_hash)
            self.assertFalse(baseline_path.stat().st_mode & 0o200)
            self.assertEqual(source_hash, sha256_file(source))
            self.assertEqual(manifest["canonicalActivityCount"], 1)
            self.assertEqual(manifest["failedCount"], 0)
            with self.assertRaisesRegex(RuntimeError, "must be different"):
                prepare_fresh_session(baseline_path, root / "baseline" / "baseline-manifest.json", baseline_path)
            self.assertEqual(sha256_file(baseline_path), baseline_hash)
            self.assertFalse(baseline_path.stat().st_mode & 0o200)
            baseline = sqlite3.connect(f"file:{baseline_path.as_posix()}?mode=ro", uri=True)
            try:
                self.assertEqual(baseline.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                with self.assertRaises(sqlite3.OperationalError):
                    baseline.execute("UPDATE MaintenanceActivities SET Title='changed' WHERE Id='LEGACY-TEST-1'")
            finally:
                baseline.close()

            session_path = root / "session" / "pmt-demo-session.db"
            session_manifest_path = root / "session" / "session-manifest.json"
            first_session = prepare_fresh_session(baseline_path, root / "baseline" / "baseline-manifest.json", session_path, session_manifest_path)
            self.assertNotEqual(baseline_path.resolve(), session_path.resolve())
            self.assertEqual(sha256_file(session_path), baseline_hash)
            session_repository = SqliteActivityRepository(session_path)
            demo_service = ActivityService(session_repository, MaintenanceActivityMutabilityPolicy("demo"))
            fields = {key: value for key, value in valid_activity("IGNORED-ID").items() if key not in {"id", "lifecycle", "priority"}}
            imported = demo_service.update("LEGACY-TEST-1", fields, 1, "PMT Member")
            self.assertTrue(imported["legacy"])
            self.assertEqual(imported["title"], "Test activity")
            staged = demo_service.transition(imported["id"], "IL2", imported["version"], "PMT Member")
            self.assertEqual(staged["lifecycle"], "IL2")
            rejected = demo_service.priority_decision(staged["id"], "Rejected", staged["version"], "Admin")
            demo_service.delete(rejected["id"], rejected["version"], "Admin")
            demo_service.create(valid_activity("SESSION-ONLY"), "User")
            resumed = resume_session(session_path, session_manifest_path)
            self.assertEqual(resumed["sessionId"], first_session["sessionId"])
            self.assertIsNotNone(session_repository.get("SESSION-ONLY"))
            self.assertIsNone(session_repository.get("LEGACY-TEST-1"))
            self.assertEqual(sha256_file(baseline_path), baseline_hash)

            prepare_fresh_session(baseline_path, root / "baseline" / "baseline-manifest.json", session_path, session_manifest_path)
            fresh_repository = SqliteActivityRepository(session_path)
            restored = fresh_repository.get("LEGACY-TEST-1")
            self.assertIsNotNone(restored)
            self.assertEqual(restored["title"], "Legacy sample")
            self.assertEqual(restored["lifecycle"], "IL1")
            self.assertEqual(restored["priority"], "Backlog")
            self.assertIsNone(fresh_repository.get("SESSION-ONLY"))
            self.assertEqual(sha256_file(baseline_path), baseline_hash)

    def test_demo_start_and_resume_wiring(self):
        from contextlib import nullcontext
        from unittest.mock import patch
        from scripts import start_demo

        session = {"sessionId": "test-session", "startedAtUtc": "now", "baselineCreatedAtUtc": "before", "baselineActivityCount": 1, "currentActivityCount": 2, "baselineSha256": "baseline-hash"}
        with patch.object(start_demo, "demo_process_lock", side_effect=lambda: nullcontext()), \
             patch.object(start_demo, "ensure_port_available"), \
             patch.object(start_demo, "prepare_fresh_session", return_value=session) as fresh, \
             patch.object(start_demo, "resume_session", return_value=session) as resume, \
             patch.object(start_demo, "verify_baseline", return_value=({"baselineSha256": "baseline-hash"}, {})) as verify, \
             patch.object(server, "main") as run_server, \
             patch.dict(os.environ):
            self.assertEqual(start_demo.main(), 0)
            fresh.assert_called_once()
            resume.assert_not_called()
            self.assertEqual(os.environ["SQLITE_DATABASE_PATH"], str(start_demo.SESSION_PATH))
            self.assertEqual(start_demo.main(resume=True), 0)
            resume.assert_called_once()
            self.assertEqual(run_server.call_count, 2)
            verify.return_value = ({"baselineSha256": "different"}, {})
            with self.assertRaisesRegex(RuntimeError, "baseline differs"):
                start_demo.main(resume=True)
            self.assertEqual(run_server.call_count, 2)

    def test_sqlite_repository_requires_a_database_path(self):
        from unittest.mock import patch
        from backend.sqlite_repository import SqliteActivityRepository

        with patch.dict(os.environ, {"SQLITE_DATABASE_PATH": ""}):
            with self.assertRaisesRegex(RuntimeError, "explicit SQLite database path"):
                SqliteActivityRepository()

    def test_attachment_metadata_uses_activity_version(self):
        created = self.create("TEST-ATTACHMENT-1")
        path = f"/maintenance-activities/{created['id']}/attachments"
        status, attachment, _ = self.request("POST", path, {"metadata": {"fileName": "case.pdf", "contentType": "application/pdf", "isBusinessCase": True}}, role="PMT Member", version=1)
        self.assertEqual(status, 201)
        self.assertEqual(attachment["version"], 2)
        status, problem, _ = self.request("DELETE", f"{path}/{attachment['Id']}", role="PMT Member", version=1)
        self.assertEqual(status, 409)
        status, _, _ = self.request("DELETE", f"{path}/{attachment['Id']}", role="PMT Member", version=2)
        self.assertEqual(status, 204)

    def test_rejected_local_soft_delete_and_legacy_import_idempotency(self):
        created = self.create("TEST-DELETE-1")
        status, stage2, _ = self.request("POST", f"/maintenance-activities/{created['id']}/lifecycle-transitions", {"targetLifecycle": "IL2"}, role="PMT Member", version=1)
        self.assertEqual(status, 200)
        status, rejected, _ = self.request("POST", f"/maintenance-activities/{created['id']}/priority-decisions", {"decision": "Rejected"}, role="Admin", version=2)
        self.assertEqual(status, 200)
        status, _, _ = self.request("DELETE", f"/maintenance-activities/{created['id']}", role="Admin", version=3)
        self.assertEqual(status, 204)
        status, body, _ = self.request("GET", f"/maintenance-activities/{created['id']}")
        self.assertEqual(status, 404)
        workbook = base64.b64encode(tiny_xlsx()).decode()
        import_body = {"fileName": "test.xlsx", "contentBase64": workbook}
        status, problem, _ = self.request("POST", "/imports/legacy-excel", import_body, role="User")
        self.assertEqual(status, 404)
        from backend.import_services import LegacyExcelImportService
        from backend.services import ApiError
        legacy_import_service = LegacyExcelImportService(server.repository)
        with self.assertRaises(ApiError) as forbidden_import:
            legacy_import_service.import_workbook(import_body, "User")
        self.assertEqual(forbidden_import.exception.status, 403)
        imported = legacy_import_service.import_workbook(import_body, "Admin")
        self.assertEqual(imported["ImportedCount"], 1)
        self.assertEqual(imported["rows"][0]["Outcome"], "ImportedWithWarnings")
        self.assertIn("source value was preserved", imported["rows"][0]["Error"])
        repeated = legacy_import_service.import_workbook(import_body, "Admin")
        self.assertEqual(repeated["SkippedCount"], 1)
        self.assertIn("first imported occurrence", repeated["rows"][0]["Error"])
        status, legacy, _ = self.request("GET", "/maintenance-activities/LEGACY-TEST-1")
        self.assertTrue(legacy["legacy"])
        self.assertEqual(legacy["requestedDate"], "2027-01-01")
        self.assertEqual(legacy["plannedCompletion"], "2027-06-01")
        self.assertEqual(legacy["financeApproval"], "Approved")
        enrichment = {"complexity": "Simple", "description": "Enriched demo seed", "function": "Division", "purpose1": "Product", "purpose2": "Technical cost-out", "scope": "PN-77, PN-78", "pctm": 5, "revenue": 1000, "capex": 0, "opex": 0, "capexOwner": "IND", "initiator": "Verifier", "driver": "Verifier", "functions": ["PD"], "divisions": ["DBS"], "pmts": ["PMT A"], "productLines": ["Line A"], "requestedDate": "2027-01-01", "plannedCompletion": "2027-06-01", "plannedStart": "2027-02-01"}
        status, legacy, _ = self.request("PATCH", "/maintenance-activities/LEGACY-TEST-1", enrichment, role="PMT Member", version=1)
        self.assertEqual(status, 200, legacy)
        self.assertTrue(legacy["legacy"])
        self.assertEqual(legacy["version"], 2)
        status, legacy, _ = self.request("POST", "/maintenance-activities/LEGACY-TEST-1/lifecycle-transitions", {"targetLifecycle": "IL2"}, role="PMT Member", version=2)
        self.assertEqual(status, 200)
        status, problem, _ = self.request("POST", "/maintenance-activities/LEGACY-TEST-1/lifecycle-transitions", {"targetLifecycle": "IL3"}, role="PMT Member", version=3)
        self.assertEqual(status, 403)
        status, legacy, _ = self.request("POST", "/maintenance-activities/LEGACY-TEST-1/priority-decisions", {"decision": "Prioritized"}, role="Admin", version=3)
        self.assertEqual(status, 200)
        status, legacy, _ = self.request("POST", "/maintenance-activities/LEGACY-TEST-1/lifecycle-transitions", {"targetLifecycle": "IL3"}, role="Admin", version=4)
        self.assertEqual(status, 200)
        compare_local = self.create("TEST-COMPARE-LOCAL")
        status, compare_local, _ = self.request("POST", f"/maintenance-activities/{compare_local['id']}/lifecycle-transitions", {"targetLifecycle": "IL2"}, role="PMT Member", version=1)
        self.assertEqual(status, 200)
        status, compare_candidates, _ = self.request("GET", "/maintenance-activities?lifecycle=IL2&search=TEST-COMPARE-LOCAL&page=1&pageSize=10", role="Admin")
        self.assertEqual(status, 200)
        self.assertEqual(compare_candidates["items"][0]["id"], "TEST-COMPARE-LOCAL")
        status, compare_legacy, _ = self.request("GET", "/maintenance-activities/LEGACY-TEST-1", role="Admin")
        self.assertEqual(status, 200)
        self.assertEqual(compare_legacy["lifecycle"], "IL3")

        rejected_body = {"fileName": "test-rejected.xlsx", "contentBase64": base64.b64encode(tiny_xlsx("LEGACY-DELETE-1", "IL2")).decode()}
        rejected_import = legacy_import_service.import_workbook(rejected_body, "Admin")
        self.assertEqual(rejected_import["ImportedCount"], 1)
        status, rejected_legacy, _ = self.request("POST", "/maintenance-activities/LEGACY-DELETE-1/priority-decisions", {"decision": "Rejected"}, role="Admin", version=1)
        self.assertEqual(status, 200)
        status, _, _ = self.request("DELETE", "/maintenance-activities/LEGACY-DELETE-1", role="Admin", version=2)
        self.assertEqual(status, 204)

    def test_mutability_policy_is_central_and_production_defaults_safe(self):
        from backend.mutability_policy import MaintenanceActivityMutabilityPolicy
        imported = {"legacy": True, "lifecycle": "IL2", "priority": "Rejected"}
        demo = MaintenanceActivityMutabilityPolicy("demo")
        production = MaintenanceActivityMutabilityPolicy("api")
        self.assertTrue(demo.can_edit(imported, "PMT Member"))
        self.assertFalse(demo.can_transition(imported, "PMT Member", "IL3"))
        self.assertTrue(demo.can_prioritize(imported, "Admin"))
        self.assertTrue(demo.can_delete(imported, "Admin"))
        self.assertFalse(production.can_edit(imported, "PMT Member"))
        self.assertFalse(production.can_prioritize(imported, "Admin"))
        self.assertFalse(production.can_delete(imported, "Admin"))

    def test_localstorage_migration_is_explicit_and_non_destructive(self):
        record = valid_activity("MIGRATION-1")
        status, first, _ = self.request("POST", "/migrations/local-storage", {"records": [record]})
        self.assertEqual(status, 200)
        self.assertEqual(first["importedCount"], 1)
        status, second, _ = self.request("POST", "/migrations/local-storage", {"records": [record]})
        self.assertEqual(second["skippedCount"], 1)
        conflict = {**record, "description": "Different local data with the same ID"}
        status, third, _ = self.request("POST", "/migrations/local-storage", {"records": [conflict]})
        self.assertEqual(third["failedCount"], 1)
        self.assertIn("Conflicting activity ID", third["rows"][0]["error"])
        status, stored, _ = self.request("GET", f"/migrations/{first['migrationId']}")
        self.assertEqual(status, 200)
        self.assertEqual(stored["migrationId"], first["migrationId"])

    def test_reference_data_and_database_health(self):
        status, purposes, _ = self.request("GET", "/reference-data/purposes")
        self.assertEqual(status, 200)
        self.assertIn({"level1": "Quality", "level2": "Red alert"}, purposes)
        status, ready, _ = self.request("GET", "/ready")
        self.assertEqual(status, 200)
        self.assertEqual(ready["mode"], "demo")
        self.assertEqual(ready["integrity"], "ok")
        self.assertEqual(ready["foreignKeyErrors"], 0)
        status, session, _ = self.request("GET", "/demo-session")
        self.assertEqual(status, 200)
        self.assertEqual(session["mode"], "demo")
        self.assertEqual(session["sessionId"], "test-demo-session")
        self.assertTrue(session["databaseResetOnNextDemoStart"])
        with self.assertRaises(RuntimeError):
            with server.repository.connect() as connection:
                connection.execute("INSERT INTO LocalStorageMigrations(MigrationId, StartedAtUtc, CompletedAtUtc, InitiatedBy, RowCount, ImportedCount, SkippedCount, FailedCount, ResultsJson) VALUES (?,?,?,?,?,?,?,?,?)", ("ROLLBACK-TEST", "now", "now", "test", 0, 0, 0, 0, "{}"))
                raise RuntimeError("rollback test")
        with server.repository.connect() as connection:
            self.assertIsNone(connection.execute("SELECT 1 FROM LocalStorageMigrations WHERE MigrationId='ROLLBACK-TEST'").fetchone())
            self.assertGreater(connection.execute("SELECT COUNT(*) FROM SchemaMigrations").fetchone()[0], 0)
            indexes = {row[1] for row in connection.execute("PRAGMA index_list(MaintenanceActivities)")}
            self.assertIn("IX_MaintenanceActivities_Lifecycle", indexes)
        with self.assertRaises(sqlite3.IntegrityError):
            with server.repository.connect() as connection:
                connection.execute("INSERT INTO MaintenanceActivityProductNumbers(MaintenanceActivityId, ProductNumber) VALUES (?, ?)", ("MISSING-ACTIVITY", "PN-FAIL"))
        self.assertEqual(server.repository.health()["integrity"], "ok")
        status, _, _ = self.request("GET", "/data/pmt-development.db")
        self.assertEqual(status, 404)
        status, _, _ = self.request("GET", "/SAM_Export_04272026022750_deduplicated.xlsx")
        self.assertEqual(status, 404)
        status, _, _ = self.request("GET", "/UI_DEV/%2e%2e/data/pmt-development.db")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()

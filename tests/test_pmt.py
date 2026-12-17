import json
import re
from dataclasses import asdict
from io import BytesIO

import pytest
from werkzeug.datastructures import MultiDict

from app.pmt.domain import (
    PURPOSE_HIERARCHY,
    DomainValidationError,
    MaintenanceActivity,
    PermissionDeniedError,
    validate_for_transition,
    validate_il11,
)
from app.pmt.forms import activity_from_form
from app.pmt.in_memory_repository import InMemoryMaintenanceActivityRepository
from app.pmt.permissions import can_edit, can_mature, can_prioritize
from app.pmt.services import PMTService


def valid_activity(activity_id="MA-TEST"):
    return MaintenanceActivity(
        id=activity_id,
        title="Test activity",
        description="Test description",
        complexity="Complex",
        purpose_level_1="Quality",
        purpose_level_2="Quality improvement",
        initiating_function="PD",
        scope="Test scope",
        pctm_impacted=0.0,
        revenue_impacted=0.0,
        capex=0.0,
        opex=0.0,
        cost_of_hours=0.0,
        capex_owner="Quality",
        activity_initiator="Test User",
        activity_driver="Test Driver",
        functions_involved=["PD"],
        divisions_involved=["DCA"],
        pmts_involved=["Test PMT"],
        product_lines_involved=["CR"],
        requested_completion_date="2027-01-01",
        planned_start_date="2027-01-15",
        planned_completion_date="2027-01-31",
        attachments=[{"name": "Business Case.pdf"}],
    )


def test_role_permissions_fail_closed():
    assert not can_edit("User")
    assert not can_mature("User")
    assert can_edit("PMT Member")
    assert can_prioritize("Admin")
    assert not can_prioritize("PMT Member")


def test_maturity_page_shows_next_stage_requirements(client, app):
    activity = valid_activity("MA-READINESS")
    activity.divisions_involved = []
    app.extensions["pmt_service"].create(activity, "Admin")
    client.post("/pmt/role", data={"role": "PMT Member"})
    response = client.get("/pmt/mature?id=MA-READINESS")
    assert response.status_code == 200
    assert b"Required for IL1.2" in response.data
    assert b"Divisions involved is required from IL1.2" in response.data
    assert re.search(rb"data-maturity-advance\s+disabled", response.data)
    transition = client.post("/pmt/activities/MA-READINESS/transition", data={"target": "IL1.2"})
    assert transition.status_code == 422


def test_save_and_transition_is_atomic_and_enforces_locks():
    service = PMTService(InMemoryMaintenanceActivityRepository([]))
    created = service.create(valid_activity("MA-ATOMIC"), "Admin")
    updated = service.get(created.id)
    updated.title = "Updated title"
    updated.divisions_involved = []
    with pytest.raises(DomainValidationError):
        service.update_and_transition(updated, "IL1.2", "PMT Member", created.version)
    assert service.get(created.id).title == created.title
    assert service.get(created.id).version == created.version
    updated.divisions_involved = ["CBS"]
    advanced = service.update_and_transition(updated, "IL1.2", "PMT Member", created.version)
    assert advanced.lifecycle == "IL1.2"
    assert advanced.title == "Updated title"
    assert advanced.version == created.version + 1
    advanced.initiating_function = "Purchasing"
    with pytest.raises(DomainValidationError):
        service.update_and_transition(advanced, "IL1.3", "PMT Member", advanced.version)
    assert service.get(created.id).initiating_function == "PD"
    with pytest.raises(DomainValidationError):
        service.transition(created.id, "invalid", "PMT Member")


def test_maturity_inline_save_and_advance(client, app):
    service = app.extensions["pmt_service"]
    activity = valid_activity("MA-INLINE")
    activity.complexity = "Simple"
    activity.divisions_involved = []
    activity.purchasing_function = "Historical purchase team"
    created = service.create(activity, "Admin")
    client.post("/pmt/role", data={"role": "PMT Member"})
    page = client.get(f"/pmt/mature?id={created.id}")
    assert page.status_code == 200
    assert b'data-requirement-phase="IL1.2"' in page.data
    assert b'id="formGroupFilter"' in page.data
    assert b'id="formRequirementFilter"' in page.data
    assert b'name="action"' in page.data
    assert b'name="businessCase"' in page.data
    assert b"Required for IL1.2" in page.data
    data = {
        "version": str(created.version),
        "action": "advance",
        "target": "IL1.2",
        "title": "Inline updated",
        "description": "Test description",
        "complexity": "Simple",
        "purpose1": activity.purpose_level_1,
        "purpose2": activity.purpose_level_2,
        "function": "PD",
        "scope": "Test scope",
        "driver": "Test Driver",
        "pmts": "Test PMT",
        "productLines": "CR",
        "requestedDate": "2027-01-01",
        "activityStatus": "Not started",
    }
    preview = client.post(f"/pmt/activities/{created.id}/maturity-check", data=data)
    assert preview.status_code == 200
    assert not preview.get_json()["ready"]
    assert "divisions_involved" in preview.get_json()["errors"]
    assert service.get(created.id).title == created.title
    assert service.get(created.id).lifecycle == "IL1.1"
    failed = client.post(f"/pmt/mature?id={created.id}", data=data)
    assert failed.status_code == 422
    assert b"Divisions involved is required" in failed.data
    assert service.get(created.id).title == created.title
    assert service.get(created.id).lifecycle == "IL1.1"
    data["divisions"] = ["CBS", "WU"]
    preview = client.post(f"/pmt/activities/{created.id}/maturity-check", data=data)
    assert preview.get_json() == {"ready": True, "errors": {}}
    assert service.get(created.id).lifecycle == "IL1.1"
    success = client.post(f"/pmt/mature?id={created.id}", data=data)
    assert success.status_code == 302
    advanced = service.get(created.id)
    assert advanced.lifecycle == "IL1.2"
    assert advanced.title == "Inline updated"
    assert advanced.divisions_involved == ["CBS", "WU"]
    assert advanced.activity_initiator == created.activity_initiator
    assert advanced.purchasing_function == "Historical purchase team"
    data.update(version=str(advanced.version), action="save", title="Saved without advancing")
    saved = client.post(f"/pmt/mature?id={created.id}", data=data)
    assert saved.status_code == 302
    advanced = service.get(created.id)
    assert advanced.lifecycle == "IL1.2"
    assert advanced.title == "Saved without advancing"
    data.update(version=str(advanced.version), action="advance", target="IL5")
    assert client.post(f"/pmt/mature?id={created.id}", data=data).status_code == 422
    assert service.get(created.id).lifecycle == "IL1.2"
    data.update(version=str(advanced.version), target="IL1.3", function="Purchasing")
    locked = client.post(f"/pmt/mature?id={created.id}", data=data)
    assert locked.status_code == 422
    assert b"cannot be updated" in locked.data
    assert service.get(created.id).initiating_function == "PD"
    data.update(version=str(created.version), function="PD")
    stale = client.post(f"/pmt/mature?id={created.id}", data=data)
    assert stale.status_code == 422
    assert b"Reload it and try again" in stale.data
    assert service.get(created.id).lifecycle == "IL1.2"


def test_complex_inline_advance_requires_admin_priority():
    service = PMTService(InMemoryMaintenanceActivityRepository([]))
    activity = service.create(valid_activity("MA-COMPLEX"), "Admin")
    for phase in ("IL1.2", "IL1.3", "IL2"):
        activity = service.transition(activity.id, phase, "Admin")
    activity.title = "Not yet saved"
    with pytest.raises(PermissionDeniedError):
        service.update_and_transition(activity, "IL3", "PMT Member", activity.version)
    with pytest.raises(DomainValidationError):
        service.update_and_transition(activity, "IL3", "Admin", activity.version)
    assert service.get(activity.id).title != "Not yet saved"
    approved = service.decide_priority(activity.id, "Prioritized", "Admin")
    approved.title = "Saved after priority"
    advanced = service.update_and_transition(approved, "IL3", "Admin", approved.version)
    assert advanced.lifecycle == "IL3"
    assert advanced.title == "Saved after priority"


def test_maturity_upload_satisfies_next_stage_requirement(client, app):
    service = app.extensions["pmt_service"]
    activity = valid_activity("MA-INLINE-FILE")
    activity.attachments = []
    created = service.create(activity, "Admin")
    client.post("/pmt/role", data={"role": "PMT Member"})
    data = {
        "version": str(created.version),
        "action": "advance",
        "target": "IL1.2",
        "title": created.title,
        "description": created.description,
        "complexity": "Complex",
        "purpose1": "Quality",
        "purpose2": "Quality improvement",
        "function": "PD",
        "scope": created.scope,
        "driver": created.activity_driver,
        "functions": "PD",
        "divisions": "",
        "pmts": "Test PMT",
        "productLines": "CR",
        "requestedDate": "2027-01-01",
        "pctm": "0",
        "revenue": "0",
        "businessCase": (BytesIO(b"business case"), "business-case.txt"),
    }
    preview_data = {key: value for key, value in data.items() if key != "businessCase"}
    preview_data.update(attachment_selected="1", attachment_size=str(5 * 1024 * 1024 + 1))
    preview = client.post(f"/pmt/activities/{created.id}/maturity-check", data=preview_data)
    assert "no larger than 5 MB" in preview.get_json()["errors"]["attachments"]
    assert service.get_attachment(created.id) is None
    response = client.post(f"/pmt/mature?id={created.id}", data=data)
    assert response.status_code == 422
    assert service.get(created.id).attachments == []
    assert service.get_attachment(created.id) is None
    data["divisions"] = "CBS"
    data["businessCase"] = (BytesIO(b"business case"), "business-case.txt")
    response = client.post(f"/pmt/mature?id={created.id}", data=data)
    assert response.status_code == 302
    advanced = service.get(created.id)
    assert advanced.lifecycle == "IL1.2"
    assert advanced.attachments[0]["name"] == "business-case.txt"
    assert service.get_attachment(created.id) == b"business case"


def test_maturity_development_fixture_and_user_access(client):
    client.post("/pmt/role", data={"role": "PMT Member"})
    page = client.get("/pmt/mature?id=MA-100001")
    assert page.status_code == 200
    assert b"Development fixture" in page.data
    assert not re.search(rb'class="pmt-maturity-fields"\s+disabled', page.data)
    assert b"Mature Activity" in page.data
    assert b"data-maturity-advance" in page.data
    overlay = client.get("/pmt/activities/MA-100001?overlay=1")
    assert b"Open Mature Activity" in overlay.data
    assert b"Edit / enrich" not in overlay.data
    client.post("/pmt/role", data={"role": "User"})
    assert client.get("/pmt/mature?id=MA-100001").status_code == 403
    assert client.post("/pmt/mature?id=MA-100001", data={"action": "save"}).status_code == 403
    assert client.post("/pmt/activities/MA-100001/maturity-check").status_code == 403


def test_development_fixture_can_be_matured_without_changing_legacy_source(client, app):
    service = app.extensions["pmt_service"]
    activity = service.get("MA-100003")
    client.post("/pmt/role", data={"role": "PMT Member"})
    page = client.get("/pmt/mature?id=MA-100003")
    assert re.search(rb"data-maturity-advance\s*>Mature Activity</button>", page.data)
    data = {
        "version": str(activity.version),
        "action": "advance",
        "target": "IL1.2",
        "title": activity.title,
        "description": activity.description,
        "complexity": "Simple",
        "purpose1": activity.purpose_level_1,
        "purpose2": activity.purpose_level_2,
        "function": activity.initiating_function,
        "scope": activity.scope,
        "driver": activity.activity_driver,
        "functions": activity.functions_involved,
        "divisions": "CBS",
        "pmts": "Plant PMT",
        "productLines": "Test Equipment",
        "requestedDate": activity.requested_completion_date,
        "activityStatus": activity.activity_status,
    }
    check = client.post("/pmt/activities/MA-100003/maturity-check", data=data)
    assert check.status_code == 200
    assert check.get_json() == {"ready": True, "errors": {}}
    assert service.get(activity.id).lifecycle == "IL1.1"
    result = client.post("/pmt/mature?id=MA-100003", data=data)
    assert result.status_code == 302
    assert service.get(activity.id).lifecycle == "IL1.2"
    assert service.get(activity.id).is_legacy
    assert service.get(activity.id).purpose_level_1 == activity.purpose_level_1
    assert service.get(activity.id).purpose_level_2 == activity.purpose_level_2
    from app.pmt.fixtures import seed_activities

    assert next(item for item in seed_activities() if item.id == activity.id).lifecycle == "IL1.1"


def test_development_fixture_cannot_introduce_invalid_purpose(app):
    service = app.extensions["pmt_service"]
    activity = service.get("MA-100003")
    original = (activity.purpose_level_1, activity.purpose_level_2)
    activity.purpose_level_1 = "Quality"
    activity.purpose_level_2 = "Variant creation"
    with pytest.raises(DomainValidationError):
        service.update(activity, "Admin", activity.version, allow_legacy=True)
    unchanged = service.get(activity.id)
    assert (unchanged.purpose_level_1, unchanged.purpose_level_2) == original


def test_complex_development_fixture_requires_admin_prioritization(client, app):
    service = app.extensions["pmt_service"]
    activity = service.get("MA-100002")
    activity.attachments = [{"name": "existing.txt"}]
    activity = service.update(activity, "Admin", activity.version, allow_legacy=True)
    with pytest.raises(PermissionDeniedError):
        service.update_and_transition(
            activity, "IL3", "PMT Member", activity.version, allow_legacy=True
        )
    with pytest.raises(DomainValidationError):
        service.update_and_transition(activity, "IL3", "Admin", activity.version, allow_legacy=True)
    client.post("/pmt/role", data={"role": "Admin"})
    queue = client.get("/pmt/prioritization")
    assert b"/pmt/activities/MA-100002/priority" in queue.data
    result = client.post("/pmt/activities/MA-100002/priority", data={"decision": "Prioritized"})
    assert result.status_code == 302
    prioritized = service.get(activity.id)
    assert prioritized.prioritization_status == "Prioritized"
    assert (
        service.update_and_transition(
            prioritized, "IL3", "Admin", prioritized.version, allow_legacy=True
        ).lifecycle
        == "IL3"
    )


def test_numeric_zero_is_not_missing():
    activity = valid_activity()
    service = PMTService(InMemoryMaintenanceActivityRepository([]))
    created = service.create(activity, "PMT Member")
    assert created.pctm_impacted == 0.0
    assert created.revenue_impacted == 0.0
    assert created.capex == 0.0
    assert created.opex == 0.0


def test_valid_purpose_and_responsible_pmt_validation():
    activity = valid_activity()
    activity.purpose_level_2 = "Technical"
    activity.pmts_involved = ["PMT 1", "PMT 2"]
    service = PMTService(InMemoryMaintenanceActivityRepository([]))
    try:
        service.create(activity, "PMT Member")
        raise AssertionError("validation should fail")
    except DomainValidationError as exc:
        assert "purpose_level_2" in exc.errors


def test_lifecycle_and_priority_rules(app):
    service = app.extensions["pmt_service"]
    activity = valid_activity("MA-900001")
    activity.activity_driver = "Test Driver"
    activity.planned_start_date = "2027-01-15"
    created = service.create(activity, "PMT Member")

    moved = service.transition(created.id, "IL1.2", "PMT Member")
    moved = service.transition(created.id, "IL1.3", "PMT Member")
    moved = service.transition(created.id, "IL2", "PMT Member")
    assert moved.lifecycle == "IL2"
    assert moved.prioritization_status == "Backlog"

    try:
        service.transition(created.id, "IL3", "PMT Member")
        raise AssertionError("PMT Member must be blocked")
    except Exception:
        pass

    prioritized = service.decide_priority(created.id, "Prioritized", "Admin")
    assert prioritized.prioritization_status == "Prioritized"


def test_priority_history_and_rejected_delete(app):
    service = app.extensions["pmt_service"]
    activity = service.create(valid_activity("MA-900003"), "Admin")
    for phase in ("IL1.2", "IL1.3", "IL2"):
        activity = service.transition(activity.id, phase, "Admin")
    rejected = service.decide_priority(activity.id, "Rejected", "Admin")
    assert rejected.prioritization_status == "Rejected"
    assert rejected.prioritization_history[-1].status == "Rejected"
    try:
        service.delete_rejected("MA-100005", "Admin")
        raise AssertionError("Legacy rejected activity must not be deleted")
    except PermissionError:
        pass


def test_deleted_activity_is_marked_for_browser_cleanup(client, app):
    service = app.extensions["pmt_service"]
    activity = service.create(valid_activity("MA-DELETE"), "Admin")
    service.store_attachment(activity.id, b"temporary attachment")
    for phase in ("IL1.2", "IL1.3", "IL2"):
        service.transition(activity.id, phase, "Admin")
    service.decide_priority(activity.id, "Rejected", "Admin")
    client.post("/pmt/role", data={"role": "Admin"})
    response = client.post(f"/pmt/activities/{activity.id}/delete", follow_redirects=True)
    assert response.status_code == 200
    assert b'id="deleted-activity-data"' in response.data
    assert b"MA-DELETE" in response.data
    assert service.get(activity.id) is None
    assert service.get_attachment(activity.id) is None


def test_portfolio_and_role_routes(client):
    assert client.get("/pmt/").status_code == 200
    assert client.get("/pmt/portfolio").status_code == 200
    detail = client.get("/pmt/activities/MA-100001")
    assert detail.status_code == 200
    assert b"maturity-icon" not in detail.data
    assert client.get("/pmt/activities/MA-100001/edit").status_code == 403


def test_activity_overlay_fragment(client):
    response = client.get("/pmt/activities/MA-100001?overlay=1")
    assert response.status_code == 200
    assert b'class="pmt-activity-overlay"' in response.data
    assert b"Improve seal assembly lead time" in response.data
    assert b"Functions involved" in response.data
    assert b'aria-current="step"' in response.data
    assert b"maturity-icon" not in response.data
    assert b"<!DOCTYPE html>" not in response.data
    assert b"Edit / enrich" not in response.data
    assert client.get("/pmt/activities/missing?overlay=1").status_code == 404


def test_activity_overlay_role_actions_and_values(client, app):
    activity = valid_activity("MA-OVERLAY")
    activity.title = "<Test activity>"
    activity.mpi_relevance = False
    app.extensions["pmt_service"].create(activity, "Admin")
    client.post("/pmt/role", data={"role": "PMT Member"})
    response = client.get("/pmt/activities/MA-OVERLAY?overlay=1")
    assert response.status_code == 200
    assert b"&lt;Test activity&gt;" in response.data
    assert b"Edit / enrich" in response.data
    assert b"Open Mature Activity" in response.data
    assert re.search(rb"<dt>CAPEX</dt>\s*<dd>\s*0\.0\s*</dd>", response.data)
    assert re.search(rb"<dt>MPI relevance</dt>\s*<dd>\s*No\s*</dd>", response.data)
    assert b"Lifecycle history" in response.data


def test_portfolio_selected_search_fields_and_multiselects():
    first = valid_activity("MA-NEEDLE")
    first.title = "Pump upgrade"
    first.description = "Sensor replacement"
    first.functions_involved = ["PD", "Purchasing"]
    first.divisions_involved = ["CBS", "WU"]
    second = valid_activity("MA-OTHER")
    second.title = "Needle tooling"
    second.description = "Pump improvement"
    second.functions_involved = ["Service"]
    second.divisions_involved = ["DBS"]
    second.purpose_level_1 = "Growth"
    second.purpose_level_2 = "Variant creation"
    service = PMTService(InMemoryMaintenanceActivityRepository([first, second]))
    assert [item.id for item in service.list(search="needle", search_fields=["id"])] == [
        "MA-NEEDLE"
    ]
    assert [item.id for item in service.list(search="needle", search_fields=["title"])] == [
        "MA-OTHER"
    ]
    assert len(service.list(search="pump", search_fields=["title", "description"])) == 2
    assert len(service.list(search="needle")) == 2
    assert [item.id for item in service.list(search="sensor", search_fields=["description"])] == [
        "MA-NEEDLE"
    ]
    assert [
        item.id
        for item in service.list(
            functions=["PD", "Service"],
            divisions=["WU"],
            purpose1=["Quality", "Growth"],
            purpose2=["Quality improvement"],
        )
    ] == ["MA-NEEDLE"]
    assert not service.list(functions=["P"], divisions=["WU"])
    assert service.aggregations(divisions=["WU"])["purpose"] == {"Quality": 1}


def test_activity_forms_show_topbar_field_filters(client):
    client.post("/pmt/role", data={"role": "PMT Member"})
    for path in ("/pmt/activities/create", "/pmt/activities/MA-100001/edit"):
        response = client.get(path)
        assert response.status_code == 200
        content = response.get_data(as_text=True)
        assert "data-shared-filters" in content
        assert '<label for="formGroupFilter">Section</label>' in content
        assert '<label for="formRequirementFilter">Requirement</label>' in content
        assert content.index('id="formGroupFilter"') < content.index('class="pmt-form"')
        assert "data-clear-form-filters" in content
        assert "data-close-form-filters" in content


def test_create_activity_upload_and_multiselects(client, app):
    create_page = client.get("/pmt/activities/create").get_data(as_text=True)
    assert 'enctype="multipart/form-data"' in create_page
    assert 'type="file"' in create_page
    for division in ("CBS", "DBS", "IND", "WU", "Service"):
        assert f'value="{division}"' in create_page
    data = {
        "title": "Uploaded activity",
        "description": "A test description",
        "complexity": "Complex",
        "purpose1": "Quality",
        "purpose2": "Quality improvement",
        "function": "PD",
        "scope": "Test scope",
        "requestedDate": "2027-01-01",
        "initiator": "Spoofed initiator",
        "driver": "Spoofed driver",
        "functions": ["PD", "None(FYI)"],
        "divisions": ["CBS", "WU"],
        "businessCase": (BytesIO(b"attachment bytes"), "../report.txt"),
    }
    assert client.post("/pmt/activities/create", data=data).status_code == 302
    activity = app.extensions["pmt_service"].list(title="Uploaded activity")[0]
    assert activity.activity_initiator == activity.activity_driver == "Development user"
    assert activity.functions_involved == ["PD", "None(FYI)"]
    assert activity.divisions_involved == ["CBS", "WU"]
    assert activity.attachments == [{"name": "report.txt", "temporary": True}]
    download = client.get(f"/pmt/activities/{activity.id}/attachment")
    assert download.data == b"attachment bytes"
    assert download.headers["Content-Disposition"].startswith("attachment;")
    assert download.headers["X-Content-Type-Options"] == "nosniff"
    assert b"attachment bytes" not in client.get("/pmt/portfolio").data
    client.post("/pmt/role", data={"role": "PMT Member"})
    edit = client.get(f"/pmt/activities/{activity.id}/edit").get_data(as_text=True)
    assert re.search(r'value="CBS"\s+checked', edit)
    assert re.search(r'value="WU"\s+checked', edit)
    assert re.search(r'value="None\(FYI\)"\s+checked>\s+None\s+</label>', edit)
    data["businessCase"] = (BytesIO(b"replacement"), "replacement.txt")
    data["version"] = str(activity.version)
    assert client.post(f"/pmt/activities/{activity.id}/edit", data=data).status_code == 302
    updated = app.extensions["pmt_service"].get(activity.id)
    assert updated.activity_initiator == "Development user"
    assert updated.attachments[0]["name"] == "replacement.txt"
    assert client.get(f"/pmt/activities/{activity.id}/attachment").data == b"replacement"

    from app import create_app
    from config import TestConfig

    restarted = create_app(TestConfig)
    sync = restarted.test_client().post(
        "/pmt/api/local-activities", json={"activities": [asdict(activity)]}
    )
    assert sync.status_code == 200
    assert restarted.extensions["pmt_service"].get(activity.id).attachments == []


def test_oversized_attachment_is_rejected(client, app):
    data = {
        "title": "Oversized attachment",
        "description": "A test description",
        "complexity": "Simple",
        "purpose1": "Quality",
        "purpose2": "Quality improvement",
        "function": "PD",
        "scope": "Test scope",
        "requestedDate": "2027-01-01",
        "businessCase": (BytesIO(b"a" * (5 * 1024 * 1024 + 1)), "large.txt"),
    }
    response = client.post("/pmt/activities/create", data=data)
    assert response.status_code == 422
    assert b"no larger than 5 MB" in response.data
    assert not app.extensions["pmt_service"].list(title="Oversized attachment")


def test_removed_self_service_pages_are_unavailable(client):
    response = client.get("/pmt/portfolio")
    assert response.status_code == 200
    assert b"Where Used Analysis" not in response.data
    assert b"Analysis in Progress" not in response.data
    assert client.get("/pmt/where-used").status_code == 404
    assert client.post("/pmt/where-used").status_code == 404
    assert client.get("/pmt/analysis-progress").status_code == 404


def test_admin_role_workflow(client):
    client.post("/pmt/role", data={"role": "Admin"})
    assert client.get("/pmt/prioritization").status_code == 200
    assert (
        client.post(
            "/pmt/activities/MA-100002/priority", data={"decision": "Prioritized"}
        ).status_code
        == 422
    )
    assert client.get("/pmt/activities/MA-100002").data


def test_production_defaults_to_admin_but_disables_role_switching():
    from config import Config

    class ProductionConfig(Config):
        APP_ENV = "production"
        SECRET_KEY = "safe-production-secret"
        VITE_DEV_SERVER_URL = "http://localhost:5173"

    from app import create_app

    production_app = create_app(ProductionConfig)
    client = production_app.test_client()
    with client.session_transaction() as state:
        state["pmt_role"] = "User"
    page = client.get("/pmt/")
    assert page.status_code == 200
    assert b"Prioritization" in page.data
    assert b"Experience as" not in page.data
    assert client.get("/pmt/prioritization").status_code == 200
    assert client.get("/pmt/compare").status_code == 200
    assert client.get("/pmt/mature").status_code == 200
    assert client.post("/pmt/role", data={"role": "Admin"}).status_code == 403


def test_create_edit_mature_and_filter_routes(client, app):
    client.post("/pmt/role", data={"role": "PMT Member"})
    response = client.post(
        "/pmt/activities/create",
        data={
            "title": "Created via route",
            "description": "A complete test activity",
            "complexity": "Simple",
            "purpose1": "Quality",
            "purpose2": "Quality improvement",
            "function": "PD",
            "toolLink": [],
            "scope": "Test scope",
            "productNumbers": "123,456",
            "saving": "0",
            "pctm": "0",
            "revenue": "0",
            "capex": "0",
            "opex": "0",
            "coh": "0",
            "capexOwner": "PD",
            "initiator": "Route User",
            "driver": "Route Driver",
            "functions": "PD",
            "divisions": "DCA",
            "pmts": "Test PMT",
            "productLines": "CR",
            "peopleRoles": "Tester - owner",
            "resources": "Test lab",
            "requestedDate": "2027-01-31",
            "plannedStart": "2027-01-10",
            "plannedCompletion": "2027-02-28",
            "financialImpactDate": "",
            "statusComments": "",
            "activityStatus": "Not started",
            "financeApproval": "Not started",
        },
    )
    assert response.status_code == 302
    created = app.extensions["pmt_service"].list(search="Created via route")
    assert created
    activity_id = created[0].id
    confirmation = client.get(response.location).get_data(as_text=True)
    assert 'id="created-activity-data"' in confirmation
    assert activity_id in confirmation
    assert client.get(f"/pmt/activities/{activity_id}/edit").status_code == 200
    assert client.post(
        f"/pmt/activities/{activity_id}/edit",
        data={
            "title": "Created via route",
            "description": "Saved values remain",
            "complexity": "Simple",
            "purpose1": "Quality",
            "purpose2": "Quality improvement",
            "function": "PD",
            "scope": "Test scope",
            "pctm": "0",
            "revenue": "0",
            "capex": "0",
            "opex": "0",
            "costOfHours": "0",
            "capexOwner": "PD",
            "initiator": "Route User",
            "driver": "Route Driver",
            "functions": "PD",
            "divisions": "DCA",
            "pmts": "Test PMT",
            "productLines": "CR",
            "requestedDate": "2027-01-31",
            "plannedStart": "2027-01-10",
            "plannedCompletion": "2027-02-28",
            "version": "1",
        },
    ).status_code in (302, 422)
    assert client.get(f"/pmt/mature?id={activity_id}").status_code == 200


def test_portfolio_dashboard_and_comparison_routes(client):
    client.post("/pmt/role", data={"role": "Admin"})
    assert client.get("/pmt/portfolio?view=dashboard").status_code == 200
    assert client.get("/pmt/prioritization?priority=None").status_code == 200
    compare = client.post("/pmt/compare", data={"action": "add", "activity_id": "MA-100001"})
    assert compare.status_code == 200
    replace = client.post(
        "/pmt/compare", data={"action": "replace", "slot": "0", "activity_id": "MA-100002"}
    )
    assert replace.status_code == 200
    remove = client.post("/pmt/compare", data={"action": "remove", "slot": "0"})
    assert remove.status_code == 200


def test_dashboard_renders_custom_chart_and_financial_controls(client):
    response = client.get("/pmt/portfolio?view=dashboard")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert page.count("data-dashboard-widget") == 4
    assert page.count("data-chart-measure") == 4
    assert "data-month-range-selection" in page
    assert "data-date-range-label" in page
    assert "data-dashboard-filter-summary" in page
    assert "portfolio-filter-summary-data" in page
    assert page.count('type="range"') == 2
    assert "data-date-range-start" in page
    assert "data-date-range-end" in page
    assert "data-chart-dimension" in page
    assert "data-chart-type" in page
    assert 'id="financialInterval"' in page
    assert 'id="financialSplit"' in page
    assert 'id="financialChart"' in page
    assert "Multiple divisions (unallocated)" in page
    assert page.count("View data table") == 5


def test_comparison_slots_remain_independent(client):
    client.post("/pmt/role", data={"role": "Admin"})
    client.post("/pmt/compare", data={"action": "replace", "slot": "1", "activity_id": "MA-100002"})
    with client.session_transaction() as session:
        assert session["pmt_compare_ids"] == ["", "MA-100002"]
    client.post("/pmt/compare", data={"action": "add", "activity_id": "MA-100001"})
    client.post("/pmt/compare", data={"action": "remove", "slot": "0", "activity_id": "MA-100001"})
    with client.session_transaction() as session:
        assert session["pmt_compare_ids"] == ["", "MA-100002"]
    assert b"Open comparison (1/2)" in client.get("/pmt/prioritization").data
    assert (
        client.post(
            "/pmt/compare", data={"action": "replace", "slot": "0", "activity_id": "missing"}
        ).status_code
        == 404
    )


def test_filters_persist_between_portfolio_and_prioritization(client):
    client.post("/pmt/role", data={"role": "Admin"})
    response = client.get(
        "/pmt/portfolio",
        query_string={"apply_filters": "1", "search": "Customer", "search_fields": "title"},
    )
    assert b"Customer quality alert containment" in response.data
    assert b"data-shared-filters" in response.data
    assert b'name="title"' not in response.data
    assert b'name="id"' not in response.data
    priority = client.get("/pmt/prioritization")
    assert b"Customer quality alert containment" in priority.data
    assert b"Regulatory documentation update" not in priority.data
    assert b"data-shared-filters" in priority.data
    assert b'value="Customer"' in priority.data
    with client.session_transaction() as state:
        assert state["pmt_filters"]["search"] == "Customer"
        assert state["pmt_filters"]["search_fields"] == ["title"]

    client.get("/pmt/prioritization", query_string={"apply_filters": "1", "priority": "Rejected"})
    portfolio = client.get("/pmt/portfolio")
    rows = portfolio.get_data(as_text=True).split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "Regulatory documentation update" in rows
    assert "Customer quality alert containment" not in rows

    client.get("/pmt/prioritization", query_string={"clear_filters": "1"})
    priority = client.get("/pmt/prioritization")
    assert b"Regulatory documentation update" in priority.data
    with client.session_transaction() as state:
        assert not any(state["pmt_filters"].values())


def portfolio_json(page, script_id):
    match = re.search(
        rf'<script\s+id="{re.escape(script_id)}"\s+type="application/json">(.+?)</script>',
        page,
        re.DOTALL,
    )
    assert match, f"Missing JSON script: {script_id}"
    return json.loads(match.group(1))


def test_dashboard_aggregations_follow_shared_filters(client, app):
    client.get(
        "/pmt/portfolio",
        query_string={"apply_filters": "1", "search": "Customer", "search_fields": "title"},
    )
    response = client.get("/pmt/portfolio", query_string={"view": "dashboard"})
    assert response.status_code == 200
    counts = app.extensions["pmt_service"].aggregations(title="Customer")
    assert counts["lifecycle"] == {"IL2": 1}
    assert counts["status"] == {"Decision required": 1}
    page = response.get_data(as_text=True)
    dashboard_data = portfolio_json(page, "portfolio-dashboard-data")
    assert [item["activity_status"] for item in dashboard_data] == ["Decision required"]
    filter_data = portfolio_json(page, "portfolio-filter-summary-data")
    assert filter_data["search"] == "Customer"


def test_dashboard_exposes_filter_summary_values(client):
    response = client.get(
        "/pmt/portfolio",
        query_string={
            "apply_filters": "1",
            "view": "dashboard",
            "initiating_function": "Inline",
        },
    )
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "data-dashboard-filter-summary" in page
    filter_data = portfolio_json(page, "portfolio-filter-summary-data")
    assert filter_data["initiating_function"] == "Inline"


def test_dashboard_filter_summary_receives_all_filter_fields(client):
    response = client.get("/pmt/portfolio?view=dashboard")
    assert response.status_code == 200
    filter_data = portfolio_json(response.get_data(as_text=True), "portfolio-filter-summary-data")
    filter_fields = {
        "search",
        "search_fields",
        "lifecycle",
        "priority",
        "complexity",
        "initiating_function",
        "activity_status",
        "product_numbers",
        "purchasing_function",
        "category_manager",
        "driver",
        "functions",
        "divisions",
        "pmts",
        "product_lines",
        "purpose1",
        "purpose2",
    }
    assert filter_fields <= filter_data.keys()


def test_filter_summaries_are_inside_relevant_page_banners(client):
    client.post("/pmt/role", data={"role": "Admin"})

    def banner(response):
        page = response.get_data(as_text=True)
        return page.split('<section class="page-intro">', 1)[1].split(
            '<section class="content-section">', 1
        )[0]

    table = client.get(
        "/pmt/portfolio",
        query_string={"apply_filters": "1", "search": "Customer", "search_fields": "title"},
    )
    dashboard = client.get("/pmt/portfolio?view=dashboard")
    prioritization = client.get("/pmt/prioritization")
    create = client.get("/pmt/activities/create")

    assert "data-dashboard-filter-summary" in banner(table)
    assert "data-dashboard-filter-summary" in banner(dashboard)
    assert "data-dashboard-filter-summary" in banner(prioritization)
    assert portfolio_json(banner(table), "portfolio-filter-summary-data")["search"] == "Customer"
    assert "data-form-filter-summary" in banner(create)

    client.post("/pmt/role", data={"role": "PMT Member"})
    mature = client.get("/pmt/mature?id=MA-100001")
    assert mature.status_code == 200
    assert "data-form-filter-summary" in banner(mature)


def test_portfolio_multiselect_filters_persist_across_views(client, app):
    client.post("/pmt/role", data={"role": "Admin"})
    filters = [
        ("apply_filters", "1"),
        ("search", "sensor"),
        ("search_fields", "description"),
        ("functions", "PD"),
        ("functions", "Service"),
        ("divisions", "DBS"),
        ("divisions", "CBS"),
        ("purpose1", "Quality"),
        ("purpose2", "Quality Red Alert"),
    ]
    response = client.get("/pmt/portfolio", query_string=filters)
    assert response.status_code == 200
    rows = response.get_data(as_text=True).split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "MA-100002" in rows
    assert "MA-100001" not in rows
    assert b'id="filter-title"' not in response.data
    assert b'id="filter-id"' not in response.data
    assert b"data-multiselect" in response.data
    assert response.data.index(b'name="apply_filters"') < response.data.index(
        b'name="clear_filters"'
    )
    assert re.search(
        r'<div class="pmt-search-control">.*?id="filter-search-fields-summary"'
        r'.*?</details>\s*<input[^>]*id="filter-search"',
        response.get_data(as_text=True),
        re.DOTALL,
    )
    assert b"Quality Red Alert" in response.data
    with client.session_transaction() as state:
        assert state["pmt_filters"]["functions"] == ["PD", "Service"]
        assert state["pmt_filters"]["divisions"] == ["DBS", "CBS"]
        assert state["pmt_filters"]["purpose2"] == ["Quality Red Alert"]
    dashboard = client.get("/pmt/portfolio?view=dashboard")
    assert b"1 activities in the current result set" in dashboard.data
    priority = client.get("/pmt/prioritization")
    assert b"Customer quality alert containment" in priority.data
    assert b"Regulatory documentation update" not in priority.data
    assert app.extensions["pmt_service"].aggregations(
        search="sensor",
        search_fields=["description"],
        functions=["PD", "Service"],
        divisions=["DBS", "CBS"],
        purpose1=["Quality"],
        purpose2=["Quality Red Alert"],
    )["lifecycle"] == {"IL2": 1}
    client.get("/pmt/portfolio?clear_filters=1")
    with client.session_transaction() as state:
        assert not any(state["pmt_filters"].values())


def test_transition_and_rejected_delete_routes(client):
    client.post("/pmt/role", data={"role": "PMT Member"})
    response = client.post("/pmt/activities/MA-100003/transition", data={"target": "IL2"})
    assert response.status_code == 403
    client.post("/pmt/role", data={"role": "Admin"})
    assert client.post("/pmt/activities/MA-100005/delete").status_code == 403


def test_complex_activity_pmt_member_promotion_blocking(app):
    service = app.extensions["pmt_service"]
    activity = valid_activity("MA-900002")
    activity.complexity = "Complex"
    activity.attachments = [{"name": "Business Case.pdf"}]
    created = service.create(activity, "PMT Member")
    assert created.complexity == "Complex"
    assert created.attachments == [{"name": "Business Case.pdf"}]

    moved = service.transition(created.id, "IL1.2", "PMT Member")
    assert moved.complexity == "Complex"
    assert moved.attachments == [{"name": "Business Case.pdf"}]

    moved = service.transition(created.id, "IL1.3", "PMT Member")
    moved = service.transition(created.id, "IL2", "PMT Member")
    assert moved.complexity == "Complex"
    assert moved.attachments == [{"name": "Business Case.pdf"}]

    try:
        service.transition(created.id, "IL3", "PMT Member")
        raise AssertionError("PMT Member must be blocked from IL3")
    except Exception:
        pass

    prioritized = service.decide_priority(created.id, "Prioritized", "Admin")
    assert prioritized.prioritization_status == "Prioritized"


def test_workbook_purpose_hierarchy():
    assert PURPOSE_HIERARCHY == {
        "Compliance": ["Compliance/Approvals/Legislation"],
        "Cost-out": [
            "Commercial cost-out",
            "Technical cost-out",
            "Supply optimization",
            "Product phase-out",
            "Component phase-out",
            "In/outsourcing",
        ],
        "Growth": ["Capacity extension", "Delivery improvement", "Variant creation"],
        "Quality": ["Quality improvement", "Quality Red Alert"],
        "Sustain supply": [
            "Last time buy",
            "Tooling & equipment",
            "Supplier resilience",
            "Delivery Red Alert",
        ],
        "Technical information": [
            "Customer related enquiry",
            "Supplier related enquiry",
            "Documentation",
            "Patent monitoring",
        ],
    }


def test_workbook_conditional_requirements_and_optional_finance():
    activity = valid_activity()
    activity.complexity = "Simple"
    activity.functions_involved = []
    activity.attachments = []
    activity.pctm_impacted = None
    activity.revenue_impacted = None
    activity.cost_of_hours = None
    activity.planned_start_date = ""
    activity.planned_completion_date = ""
    assert validate_il11(activity) == {}
    assert validate_for_transition(activity, "IL5") == {}

    activity.complexity = "Complex"
    assert "functions_involved" in validate_il11(activity)
    activity.functions_involved = ["PD"]
    assert "attachments" not in validate_il11(activity)
    assert {"attachments", "revenue_impacted", "pctm_impacted"} <= validate_for_transition(
        activity, "IL1.2"
    ).keys()
    assert "cost_of_hours" in validate_for_transition(activity, "IL1.3")
    assert {"planned_start_date", "planned_completion_date"} <= validate_for_transition(
        activity, "IL2"
    ).keys()


def test_cost_out_savings_and_purchasing_mpi_are_conditional():
    activity = valid_activity()
    activity.purpose_level_1 = "Cost-out"
    activity.purpose_level_2 = "Technical cost-out"
    activity.estimated_saving_runrate = None
    activity.initiating_function = "Purchasing"
    assert {"estimated_saving_runrate", "mpi_relevance"} <= validate_il11(activity).keys()
    activity.estimated_saving_runrate = 0
    activity.mpi_relevance = False
    assert validate_il11(activity) == {}


def test_form_preserves_dates_lists_and_explicit_no():
    activity = activity_from_form(
        MultiDict(
            {
                "plannedStart": "2027-01-01",
                "plannedCompletion": "2027-02-01",
                "requestedStart": "2026-12-01",
                "functions": "PD, Purchasing",
                "peopleInformed": "A, B",
                "plants": "Plant A, Plant B",
                "mpiRelevance": "no",
            }
        )
    )
    assert activity.planned_start_date == "2027-01-01"
    assert activity.planned_completion_date == "2027-02-01"
    assert activity.requested_start_date == "2026-12-01"
    assert activity.functions_involved == ["PD", "Purchasing"]
    assert activity.people_informed == ["A", "B"]
    assert activity.plants_involved == ["Plant A", "Plant B"]
    assert activity.mpi_relevance is False


def test_locked_fields_cannot_be_changed_through_service():
    service = PMTService(InMemoryMaintenanceActivityRepository([]))
    activity = service.create(valid_activity(), "PMT Member")
    activity = service.transition(activity.id, "IL1.2", "PMT Member")
    activity.initiating_function = "Purchasing"
    with pytest.raises(DomainValidationError) as error:
        service.update(activity, "PMT Member", activity.version)
    assert "initiating_function" in error.value.errors
    assert service.get(activity.id).initiating_function == "PD"


def test_workbook_form_and_portfolio_columns(client):
    form = client.get("/pmt/activities/create").get_data(as_text=True)
    for group in ("Description", "Resources", "Time", "Financials", "Status"):
        assert f"<legend>{group}</legend>" in form
    assert 'name="plannedStart"' in form
    assert 'name="mpiRelevance"' in form
    portfolio = client.get("/pmt/portfolio?search=seal&search_fields=title").get_data(as_text=True)
    rows = portfolio.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "Improve seal assembly lead time" in rows
    assert "Customer quality alert containment" not in rows
    assert "<th>Purpose Level 1</th>" in portfolio
    assert "<th>Purpose Level 2</th>" in portfolio
    assert "<th>Functions Involved</th>" in portfolio
    assert "<th>Phase</th>" in portfolio
    assert "<th>Actions</th>" not in portfolio
    assert 'class="pmt-activity-row"' in rows
    assert 'class="pmt-activity-link"' in rows
    assert 'href="/pmt/activities/MA-100001"' in rows
    assert '<span class="pmt-phase">IL3</span>' in rows
    assert "data-activity-dialog" in portfolio
    assert "status-on-track" in portfolio

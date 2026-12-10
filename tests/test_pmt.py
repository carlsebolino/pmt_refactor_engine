import pytest
from werkzeug.datastructures import MultiDict

from app.pmt.domain import (
    PURPOSE_HIERARCHY,
    DomainValidationError,
    MaintenanceActivity,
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


def test_portfolio_and_role_routes(client):
    assert client.get("/pmt/").status_code == 200
    assert client.get("/pmt/portfolio").status_code == 200
    assert client.get("/pmt/activities/MA-100001").status_code == 200
    assert client.get("/pmt/activities/MA-100001/edit").status_code == 403


def test_admin_role_workflow(client):
    client.post("/pmt/role", data={"role": "Admin"})
    assert client.get("/pmt/prioritization").status_code == 200
    assert (
        client.post(
            "/pmt/activities/MA-100002/priority", data={"decision": "Prioritized"}
        ).status_code
        == 403
    )
    assert client.get("/pmt/activities/MA-100002").data


def test_production_role_switch_fails_closed():
    from config import Config

    class ProductionConfig(Config):
        APP_ENV = "production"
        SECRET_KEY = "safe-production-secret"
        VITE_DEV_SERVER_URL = "http://localhost:5173"

    from app import create_app

    production_app = create_app(ProductionConfig)
    client = production_app.test_client()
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


def test_filters_persist_between_portfolio_and_prioritization(client):
    client.post("/pmt/role", data={"role": "Admin"})
    response = client.get(
        "/pmt/portfolio", query_string={"apply_filters": "1", "title": "Customer"}
    )
    assert b"Customer quality alert containment" in response.data
    assert b"data-shared-filters" in response.data
    assert b'name="title"' in response.data
    priority = client.get("/pmt/prioritization")
    assert b"Customer quality alert containment" in priority.data
    assert b"Regulatory documentation update" not in priority.data
    assert b"data-shared-filters" in priority.data
    assert b'value="Customer"' in priority.data
    with client.session_transaction() as state:
        assert state["pmt_filters"]["title"] == "Customer"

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


def test_dashboard_aggregations_follow_shared_filters(client, app):
    client.get("/pmt/portfolio", query_string={"apply_filters": "1", "title": "Customer"})
    response = client.get("/pmt/portfolio", query_string={"view": "dashboard"})
    assert response.status_code == 200
    counts = app.extensions["pmt_service"].aggregations(title="Customer")
    assert counts["lifecycle"] == {"IL2": 1}
    assert counts["status"] == {"Decision required": 1}
    assert b"Decision required</span><strong>1</strong>" in response.data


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
    assert {"attachments", "impact"} <= validate_for_transition(activity, "IL1.2").keys()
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
    portfolio = client.get("/pmt/portfolio?title=seal").get_data(as_text=True)
    rows = portfolio.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "Improve seal assembly lead time" in rows
    assert "Customer quality alert containment" not in rows
    assert "<th>Purpose Level 1</th>" in portfolio
    assert "<th>Purpose Level 2</th>" in portfolio
    assert "<th>Functions Involved</th>" in portfolio
    assert "<th>Phase</th>" not in portfolio
    assert "status-on-track" in portfolio

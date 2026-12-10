from app.pmt.domain import MaintenanceActivity


def parse_optional_float(form, name: str) -> float | None:
    raw = form.get(name)
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def parse_collection(form, name: str) -> list[str]:
    values = form.getlist(name)
    return [part.strip() for value in values for part in value.split(",") if part.strip()]


def activity_from_form(form, existing: MaintenanceActivity | None = None) -> MaintenanceActivity:
    activity = existing or MaintenanceActivity(id="", title="")
    activity.title = form.get("title", "").strip()
    activity.description = form.get("description", "").strip()
    activity.complexity = form.get("complexity", "Simple")
    activity.purpose_level_1 = form.get("purpose1", "")
    activity.purpose_level_2 = form.get("purpose2", "")
    activity.initiating_function = form.get("function", "")
    activity.functional_tool_link = form.get("toolLink", "").strip()
    activity.scope = form.get("scope", "").strip()
    activity.affected_product_numbers = parse_collection(form, "productNumbers")
    activity.estimated_saving_runrate = parse_optional_float(form, "saving")
    activity.pctm_impacted = parse_optional_float(form, "pctm")
    activity.revenue_impacted = parse_optional_float(form, "revenue")
    activity.capex = parse_optional_float(form, "capex")
    activity.opex = parse_optional_float(form, "opex")
    activity.cost_of_hours = parse_optional_float(form, "coh")
    activity.capex_owner = form.get("capexOwner", "").strip()
    activity.activity_initiator = form.get("initiator", "Current user").strip() or "Current user"
    activity.activity_driver = form.get("driver", "Current user").strip() or "Current user"
    activity.functions_involved = parse_collection(form, "functions")
    activity.people_informed = parse_collection(form, "peopleInformed")
    activity.plants_involved = parse_collection(form, "plants")
    activity.divisions_involved = parse_collection(form, "divisions")
    activity.pmts_involved = parse_collection(form, "pmts")
    activity.product_lines_involved = parse_collection(form, "productLines")
    activity.people_and_roles = parse_collection(form, "peopleRoles")
    activity.resources = form.get("resources", "").strip()
    activity.requested_start_date = form.get("requestedStart", "").strip()
    requested_date = form.get("requestedDate", "").strip()
    activity.requested_completion_date = requested_date
    activity.planned_start_date = form.get("plannedStart", "").strip()
    activity.planned_completion_date = form.get("plannedCompletion", "").strip()
    activity.financial_impact_date = form.get("financialImpactDate", "").strip() or requested_date
    activity.purchasing_function = form.get("purchasingFunction", "").strip()
    activity.category_manager = form.get("categoryManager", "").strip()
    mpi_relevance = form.get("mpiRelevance", "")
    activity.mpi_relevance = None if mpi_relevance == "" else mpi_relevance == "yes"
    activity.next_pmt_review = form.get("nextPmtReview", "").strip()
    activity.status_comments = form.get("statusComments", "").strip()
    activity.activity_status = form.get("activityStatus", activity.activity_status)
    activity.finance_approval = form.get("financeApproval", activity.finance_approval)
    attachment_name = form.get("businessCase", "").strip()
    if not activity.attachments or attachment_name != activity.attachments[0].get("name"):
        activity.attachments = (
            [{"name": attachment_name, "placeholder": True}] if attachment_name else []
        )
    return activity

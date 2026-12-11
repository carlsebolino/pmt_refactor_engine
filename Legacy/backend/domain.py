"""Domain validation and conversions for the local PMT API."""
from __future__ import annotations

from datetime import date
from typing import Any

PURPOSES = {
    "Quality": ["Red alert", "Customer Q", "Manufacturing Q", "CPI"],
    "Compliance": ["Regulatory compliance"],
    "Supply continuity": ["Last time buy", "Tool refurb/renewal", "Resourcing", "Manufacturing support"],
    "Growth": ["Variant creation", "Customer support", "Leadtime/Delivery improvement"],
    "Cost-out": ["Technical", "Commercial", "3PO", "Working capital"],
    "Footprint": ["Group footprint", "Division footprint", "In/outsourcing"],
}
FUNCTIONS = ["PD", "S&M", "AME/Plant", "Purchasing", "Quality", "Service", "Other"]
COMPLEXITIES = ["Simple", "Complex", "Project"]
PRIORITY_STATUSES = ["Backlog", "Prioritized", "Rejected"]
ACTIVITY_STATUSES = ["Not started", "On track", "Challenged", "Decision required"]
LIFECYCLE_STAGES = ["IL1", "IL2", "IL3", "IL4", "IL5"]

# Attribute ids and their lifecycle phases mirror the existing UI attribute master.
MANDATORY_BY_STAGE = {
    1: ["complexity", "description", "function", "purpose1", "purpose2", "scope", "title", "pctm", "revenue", "capex", "opex", "capexOwner", "initiator", "functions", "requestedDate", "divisions", "pmts", "productLines", "plannedCompletion"],
    2: ["driver", "plannedStart"],
    3: ["activityStatus"],
    4: [],
    5: [],
}
FIELD_TO_COLUMN = {
    "id": "Id", "title": "Title", "description": "Description", "complexity": "Complexity",
    "lifecycle": "Lifecycle", "priority": "PrioritizationStatus", "activityStatus": "ActivityStatus",
    "purpose1": "PurposeLevel1", "purpose2": "PurposeLevel2", "function": "InitiatingFunction",
    "toolLink": "FunctionalToolLink", "scope": "Scope", "saving": "EstimatedSavingRunrate",
    "pctm": "PctmImpacted", "revenue": "RevenueImpacted", "capex": "Capex", "opex": "Opex",
    "coh": "CostOfHours", "capexOwner": "CapexOwner", "initiator": "ActivityInitiator",
    "driver": "ActivityDriver", "requestedDate": "RequestedCompletionDate",
    "plannedStart": "PlannedStartDate", "plannedCompletion": "PlannedCompletionDate",
    "financialImpactDate": "FinancialImpactDate", "statusComments": "StatusComments",
    "financeApproval": "FinanceApproval", "attachment": "AttachmentMetadata",
}
MULTI_FIELDS = {
    "productNumbers": "MaintenanceActivityProductNumbers",
    "functions": "MaintenanceActivityFunctions",
    "divisions": "MaintenanceActivityDivisions",
    "pmts": "MaintenanceActivityPmts",
    "productLines": "MaintenanceActivityProductLines",
}


def split_values(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    values = value if isinstance(value, list) else str(value).replace(";", ",").split(",")
    return list(dict.fromkeys(str(item).strip() for item in values if str(item).strip()))


def validate_activity(activity: dict[str, Any], stage: int | None = None, creating: bool = False) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {}

    def add(key: str, message: str) -> None:
        errors.setdefault(key, []).append(message)

    if not str(activity.get("id", "")).strip():
        add("id", "Activity ID is required.")
    if not str(activity.get("title", "")).strip():
        add("title", "Title is required.")
    is_legacy_origin = activity.get("source") == "LegacyExcel"
    if not is_legacy_origin:
        if activity.get("purpose1") and activity.get("purpose1") not in PURPOSES:
            add("purpose1", "Select a valid Purpose Level 1.")
        if activity.get("purpose2") and activity.get("purpose2") not in PURPOSES.get(activity.get("purpose1"), []):
            add("purpose2", "Purpose Level 2 must belong to Purpose Level 1.")
        if activity.get("complexity") and activity["complexity"] not in COMPLEXITIES:
            add("complexity", "Select a valid complexity.")
        if activity.get("function") and activity["function"] not in FUNCTIONS:
            add("function", "Select a valid initiating function.")
    if activity.get("priority") and activity["priority"] not in PRIORITY_STATUSES:
        add("priority", "Select a valid prioritization status.")
    if activity.get("activityStatus") and activity["activityStatus"] not in ACTIVITY_STATUSES and activity.get("source") != "LegacyExcel":
        add("activityStatus", "Select a valid activity status.")
    lifecycle = activity.get("lifecycle", "IL1")
    if lifecycle not in LIFECYCLE_STAGES:
        add("lifecycle", "Select a valid lifecycle stage.")
    required_stage = stage or (int(lifecycle[-1]) if lifecycle in LIFECYCLE_STAGES else 1)
    if creating:
        required_stage = 1
    for required_phase in range(1, required_stage + 1):
        for field in MANDATORY_BY_STAGE.get(required_phase, []):
            value = activity.get(field)
            if field in MULTI_FIELDS:
                present = split_values(value)
            else:
                present = value not in (None, "", [])
            if not present:
                add(field, f"{field} is required from IL{required_phase} onward.")
    if activity.get("source") != "LegacyExcel":
        responsible_pmts = split_values(activity.get("pmts"))
        if len(responsible_pmts) != 1:
            add("pmts", "Exactly one responsible PMT is required.")
    for key in ("requestedDate", "plannedStart", "plannedCompletion", "financialImpactDate"):
        value = activity.get(key)
        if value:
            try:
                date.fromisoformat(str(value)[:10])
            except ValueError:
                # Imported legacy workbook dates may be descriptive; API edits must use ISO dates.
                if activity.get("source") != "LegacyExcel":
                    add(key, "Use an ISO date in YYYY-MM-DD format.")
    if errors:
        return errors
    return {}


def to_ui(row: dict[str, Any], related: dict[str, list[str]]) -> dict[str, Any]:
    result = {key: row.get(column) for key, column in FIELD_TO_COLUMN.items()}
    result.update({
        "id": row["Id"], "lifecycle": row["Lifecycle"], "priority": row["PrioritizationStatus"],
        "prioritized": row["PrioritizationStatus"] == "Prioritized", "legacy": bool(row["IsLegacy"]),
        "source": row["Source"], "version": row["Version"], "isDeleted": bool(row["IsDeleted"]),
        "activityState": row["Lifecycle"], "activityDriver": row["ActivityDriver"],
        "categoryManager": "", "purchasingFunction": "", "functionsLevel1": "",
        "activityTypeLevel2": row["PurposeLevel2"], "financialValues": {
            "saving": row["EstimatedSavingRunrate"], "capex": row["Capex"], "opex": row["Opex"],
            "otherCosts": "", "revenue": row["RevenueImpacted"],
        },
    })
    result.update({key: related.get(key, []) for key in MULTI_FIELDS})
    result["functions"] = related.get("functions", [])
    result["divisions"] = related.get("divisions", [])
    result["pmts"] = related.get("pmts", [])
    result["productLines"] = related.get("productLines", [])
    result["peopleRoles"] = ", ".join(related.get("peopleRoles", []))
    result["scope"] = row["Scope"]
    result["legacy"] = bool(row["IsLegacy"])
    result["createdAtUtc"] = row["CreatedAtUtc"]
    result["updatedAtUtc"] = row["UpdatedAtUtc"]
    result["createdBy"] = row["CreatedBy"]
    result["updatedBy"] = row["UpdatedBy"]
    return result

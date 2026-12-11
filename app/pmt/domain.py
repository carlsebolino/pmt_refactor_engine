from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

LIFECYCLES = ("IL1.1", "IL1.2", "IL1.3", "IL2", "IL3", "IL4", "IL5")
LIFECYCLE_NAMES = {
    "IL1.1": "Describe",
    "IL1.2": "Backoffice Review",
    "IL1.3": "Functional Review",
    "IL2": "Prioritization & Planning",
    "IL3": "Detailing",
    "IL4": "Implementation",
    "IL5": "Completed",
}
PRIORITIES = ("Backlog", "Prioritized", "Rejected")
ACTIVITY_STATUSES = ("Not started", "On track", "Challenged", "Decision required")
COMPLEXITIES = ("Simple", "Complex")
PURPOSE_HIERARCHY = {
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
INITIATING_FUNCTIONS = (
    "PD",
    "S&M",
    "Manufacturing",
    "Purchasing",
    "Product quality",
    "Supplier quality",
    "Service",
    "Ops strategy",
    "Other",
)
NONE_FUNCTION = "None(FYI)"
FUNCTIONS_INVOLVED = (
    "PD",
    "S&M",
    "AME/Plant",
    "Purchasing",
    "Product quality",
    "Supplier quality",
    "Service",
    "Other",
    NONE_FUNCTION,
)
PMTS_INVOLVED = (
    "End Suction",
    "Inline",
    "Split case",
    "Circulator Box-MixIt",
    "Controls & Panels & Hydro Booster & Modular",
    "Fire & Fire Systems",
    "CBS Large Circulator",
    "DBS - Circulators",
    "Domestic Boosting - Grundfos",
    "Domestic WW & Drainage",
    "Domestic WW & Drainage- DAB-deleted",
    "MG",
    "Sourced Motors",
    "Connectivity",
    "BM",
    "CM/MT",
    "CR",
    "MGE & Drives",
    "Sensor",
    "Dosing & Disinfection",
    "MUNI",
    "WU Controls",
    "WU Submersibles",
)
_PRODUCT_LINES = (
    ("HWR00", "UP Hot Water Recirc"),
    ("MUE", "Medium E"),
    ("MUS", "Medium S"),
    ("SUE", "Small UP E"),
    ("SUPT", "Small UP S"),
    ("ZIRAC", "Acc. DBS HVAC"),
    ("DRAIN", "Drainage pumps"),
    ("DWS", "Domestic Booster"),
    ("LIFTS", "Lifting Stations"),
    ("ZDWAC", "Acc. Dom. Cold Water"),
    ("HVM3", "HVAC OEM MISC"),
    ("OUPS", "UPS/R"),
    ("PUPE", "UPE/R"),
    ("ZMIS0", "Misc. DBS"),
    ("1CIRS", "Boxed Solutions"),
    ("2LAU2", "Large UP"),
    ("2LAUE", "Large UPE"),
    ("2MUE", "Medium E"),
    ("2SMUP", "Small MAGNA E"),
    ("3BESS", "BLOC/NORM E st steel"),
    ("3BLCE", "BLOC-E PUMPS"),
    ("3BLOC", "BLOC PUMPS"),
    ("3BNSS", "BLOC/NORM st. steel"),
    ("3ESUC", "End Suction PACO"),
    ("3NKE", "NORM-E PUMPS"),
    ("3NORP", "NORM PUMPS"),
    ("4INLE", "In-line E"),
    ("4INLI", "In-line S"),
    ("4INLP", "Inline PACO/Peerless"),
    ("5HSC", "SPLITCASE"),
    ("5SPKA", "Splitcase KP + AE"),
    ("5SPVA", "Splitcase variants"),
    ("SINMI", "SINGLE STAGE MISC"),
    ("ZADCA", "Advanced Core acc."),
    ("LYE", "LightYear E-pumps"),
    ("ZLYMI", "LightYear MICS"),
    ("AXSYS", "Auxillery systems he"),
    ("CONT", "MPC CONTROLS"),
    ("CRBS2", "Booster and controls"),
    ("FISYS", "FIRE SYSTEMS"),
    ("IGSYS", "District Energy Sol."),
    ("MOSYS", "Modular Systems"),
    ("ZSYSA", "System accessories"),
    ("ZMIS1", "Misc. CBS"),
    ("CONT1", "Connectivity"),
    ("DIS3", "DISINFECTION"),
    ("DOS3", "DOSING"),
    ("SENS2", "Sensor"),
    ("BM000", "BM"),
    ("CM", "CM"),
    ("CME", "CME"),
    ("DRIV1", "Drives"),
    ("LCR", "LARGE CR"),
    ("LCREE", "LARGE CRE"),
    ("MHP", "MHP"),
    ("MOT1", "Motors"),
    ("MT000", "MT Pumps"),
    ("MTE00", "MTE Pumps"),
    ("SCREE", "SMALL CRE"),
    ("SMCR", "SMALL CR"),
    ("ZMUAC", "Multi-st./Motor acc."),
    ("INSOL", "Integrated solutions"),
    ("ZMIS2", "Misc. IN"),
    ("CONT2", "Controls WU"),
    ("ZCMAC", "Control Monitor acc."),
    ("REN", "RENEWABLES"),
    ("SPLAR", "LARGE SUBMERSIBLES"),
    ("SPSM", "SP Small"),
    ("SQ", "SQ"),
    ("ZSUBA", "Submersible acc."),
    ("AGIRE", "AGITATORS"),
    ("DEWAT", "DEWATERING PUMPS"),
    ("GATES", "Gate solutions"),
    ("KJI", "GPK Pumps"),
    ("PREFA", "PREFAB PUMPING STAT"),
    ("SEWAG", "Sewage pumps"),
    ("WWLMI", "WW LARGE MISC"),
    ("ZWWLA", "WW Accessories"),
    ("ZMIS3", "Misc. WU"),
    ("SOFFE", "Service offerings"),
    ("SSPKI", "SPAREPARTS-KITS"),
    ("LIFLI", "Lifelink"),
    ("WTREA", "Water Treatment"),
    ("ZMIS5", "Misc. EWT"),
    ("SEGMI", "Misc."),
    ("PUWPR", "WU Parts"),
    ("PUWPS", "PES Blue"),
    ("PUWPU", "WU Pump"),
    ("PUFFC", "Fire Connect"),
    ("PUFPR", "Fire Parts"),
    ("PUFPS", "PES Fire"),
    ("PUFPU", "Fire Pump"),
    ("PUSPR", "Selma Parts"),
    ("PUSPU", "Selma Pump"),
)
PRODUCT_LINES_INVOLVED = tuple(f"{code} - {name}" for code, name in _PRODUCT_LINES)
FIELD_LOCK_PHASES = {
    "initiating_function": "IL1.2",
    "activity_initiator": "IL1.2",
    "divisions_involved": "IL1.3",
    "pmts_involved": "IL1.3",
    "product_lines_involved": "IL1.3",
    "purpose_level_1": "IL2",
    "purpose_level_2": "IL2",
    "requested_start_date": "IL2",
    "requested_completion_date": "IL2",
    "complexity": "IL4",
    **dict.fromkeys(
        (
            "title",
            "description",
            "scope",
            "affected_product_numbers",
            "attachments",
            "functional_tool_link",
            "activity_driver",
            "people_informed",
            "functions_involved",
            "capex_owner",
            "people_and_roles",
            "planned_start_date",
            "planned_completion_date",
            "revenue_impacted",
            "pctm_impacted",
            "cost_of_hours",
            "next_pmt_review",
            "activity_status",
            "status_comments",
        ),
        "IL5",
    ),
}


class DomainValidationError(ValueError):
    def __init__(self, errors: dict[str, str]):
        super().__init__("Maintenance Activity validation failed")
        self.errors = errors


class TransitionError(DomainValidationError):
    pass


class PermissionDeniedError(PermissionError):
    pass


@dataclass
class LifecycleHistoryEntry:
    from_lifecycle: str
    to_lifecycle: str
    actor_role: str
    timestamp: str
    comment: str = ""


@dataclass
class PrioritizationHistoryEntry:
    status: str
    actor_role: str
    timestamp: str
    comment: str = ""


@dataclass
class MaintenanceActivity:
    id: str
    title: str
    description: str = ""
    complexity: str = "Simple"
    lifecycle: str = "IL1"
    prioritization_status: str = "Backlog"
    activity_status: str = "Not started"
    purpose_level_1: str = ""
    purpose_level_2: str = ""
    initiating_function: str = ""
    functional_tool_link: str = ""
    scope: str = ""
    affected_product_numbers: list[str] = field(default_factory=list)
    estimated_saving_runrate: float | None = None
    pctm_impacted: float | None = None
    revenue_impacted: float | None = None
    capex: float | None = None
    opex: float | None = None
    cost_of_hours: float | None = None
    capex_owner: str = ""
    activity_initiator: str = ""
    activity_driver: str = ""
    functions_involved: list[str] = field(default_factory=list)
    people_informed: list[str] = field(default_factory=list)
    plants_involved: list[str] = field(default_factory=list)
    divisions_involved: list[str] = field(default_factory=list)
    pmts_involved: list[str] = field(default_factory=list)
    product_lines_involved: list[str] = field(default_factory=list)
    people_and_roles: list[str] = field(default_factory=list)
    resources: str = ""
    requested_start_date: str = ""
    requested_completion_date: str = ""
    planned_start_date: str = ""
    planned_completion_date: str = ""
    financial_impact_date: str = ""
    status_comments: str = ""
    next_pmt_review: str = ""
    finance_approval: str = "Not started"
    attachments: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    created_by: str = "Development User"
    updated_at: str = ""
    updated_by: str = ""
    version: int = 1
    lifecycle_history: list[LifecycleHistoryEntry] = field(default_factory=list)
    prioritization_history: list[PrioritizationHistoryEntry] = field(default_factory=list)
    is_legacy: bool = False
    mpi_relevance: bool | None = None
    purchasing_function: str = ""
    category_manager: str = ""

    def __post_init__(self) -> None:
        if self.lifecycle == "IL1":
            self.lifecycle = "IL1.1"
        if not self.financial_impact_date:
            self.financial_impact_date = self.requested_completion_date


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def valid_purpose(purpose1: str, purpose2: str) -> bool:
    return purpose2 in PURPOSE_HIERARCHY.get(purpose1, [])


def validate_il11(ma: MaintenanceActivity) -> dict[str, str]:
    errors: dict[str, str] = {}
    required = {
        "title": "Title",
        "description": "Description",
        "complexity": "Complexity",
        "purpose_level_1": "Purpose Level 1",
        "purpose_level_2": "Purpose Level 2",
        "initiating_function": "Initiating function",
        "scope": "Scope / Product Numbers",
        "activity_initiator": "Activity initiator",
        "activity_driver": "Activity driver",
        "requested_completion_date": "Requested completion date",
    }
    for field_name, label in required.items():
        value = getattr(ma, field_name)
        if value is None or (isinstance(value, str) and not value.strip()) or value == []:
            errors[field_name] = f"{label} is required."
    if not ma.is_legacy and not valid_purpose(ma.purpose_level_1, ma.purpose_level_2):
        errors["purpose_level_2"] = "Purpose Level 2 must belong to Purpose Level 1."
    if ma.complexity not in COMPLEXITIES:
        errors["complexity"] = "Select Simple or Complex."
    if ma.complexity == "Complex" and not ma.functions_involved:
        errors["functions_involved"] = "Functions Involved is required for Complex activities."
    if ma.initiating_function == "Purchasing" and ma.mpi_relevance is None:
        errors["mpi_relevance"] = "MPI relevance is required for Purchasing activities."
    if ma.purpose_level_1 == "Cost-out" and ma.estimated_saving_runrate is None:
        errors["estimated_saving_runrate"] = "Estimated saving is required for Cost-out activities."
    return errors


validate_il1 = validate_il11


def validate_for_transition(ma: MaintenanceActivity, target: str) -> dict[str, str]:
    if target not in LIFECYCLES:
        return {"lifecycle": "Unknown lifecycle stage."}

    errors = validate_il11(ma)
    if target == "IL1.1":
        return errors

    for field_name, label in (
        ("divisions_involved", "Divisions involved"),
        ("pmts_involved", "PMTs involved"),
        ("product_lines_involved", "Product lines involved"),
    ):
        if not getattr(ma, field_name):
            errors[field_name] = f"{label} is required from IL1.2."

    if ma.complexity == "Complex" and not ma.attachments:
        errors["attachments"] = "An attachment is required for Complex activities after IL1.1."

    if ma.complexity == "Complex":
        if ma.revenue_impacted is None:
            errors["revenue_impacted"] = "Revenue is required for Complex activities at IL1.2."
        if ma.pctm_impacted is None:
            errors["pctm_impacted"] = "PCTM is required for Complex activities at IL1.2."

    if target in {"IL2", "IL3", "IL4", "IL5"}:
        if ma.capex is not None and ma.capex != 0 and not ma.capex_owner:
            errors["capex_owner"] = "CAPEX owner is required at IL2 when CAPEX is entered."
        if ma.complexity == "Complex":
            if not ma.planned_start_date:
                errors["planned_start_date"] = (
                    "Planned start date is required for Complex activities at IL2."
                )
            if not ma.planned_completion_date:
                errors["planned_completion_date"] = (
                    "Planned completion date is required for Complex activities at IL2."
                )

    if (
        target in {"IL3", "IL4", "IL5"}
        and ma.complexity == "Complex"
        and ma.prioritization_status != "Prioritized"
    ):
        errors["prioritization_status"] = (
            "Complex activities require Admin prioritization before moving from IL2 to IL3."
        )

    if target in {"IL2", "IL3", "IL4", "IL5"} and not ma.activity_status:
        errors["activity_status"] = "Activity status is required at IL2."
    if (
        target in {"IL1.3", "IL2", "IL3", "IL4", "IL5"}
        and ma.complexity == "Complex"
        and ma.cost_of_hours is None
    ):
        errors["cost_of_hours"] = "Cost of Hours is required for Complex activities at IL1.3."
    return errors

from app.pmt.domain import (
    FIELD_LOCK_PHASES,
    LIFECYCLES,
    DomainValidationError,
    LifecycleHistoryEntry,
    MaintenanceActivity,
    PermissionDeniedError,
    PrioritizationHistoryEntry,
    TransitionError,
    utc_now,
    validate_for_transition,
    validate_il1,
)
from app.pmt.permissions import require_admin, require_edit, require_mature
from app.pmt.repositories import MaintenanceActivityRepository


class PMTService:
    def __init__(self, repository: MaintenanceActivityRepository):
        self.repository = repository

    def list(self, **filters: str) -> list[MaintenanceActivity]:
        return self.repository.list(**filters)

    def get(self, activity_id: str) -> MaintenanceActivity | None:
        return self.repository.get(activity_id)

    def create(self, activity: MaintenanceActivity, role: str) -> MaintenanceActivity:
        errors = validate_il1(activity)
        if errors:
            raise DomainValidationError(errors)
        activity.id = activity.id or self._next_id()
        activity.lifecycle = "IL1.1"
        activity.prioritization_status = "Backlog"
        activity.activity_status = "Not started"
        activity.created_by = role
        activity.updated_by = role
        activity.updated_at = utc_now()
        activity.lifecycle_history = [
            LifecycleHistoryEntry("", "IL1.1", role, utc_now(), "Maintenance Activity created")
        ]
        return self.repository.create(activity)

    def update(
        self, activity: MaintenanceActivity, role: str, expected_version: int
    ) -> MaintenanceActivity:
        require_edit(role)
        current = self.repository.get(activity.id)
        if current is None:
            raise KeyError(activity.id)
        if current.is_legacy:
            raise PermissionDeniedError("Legacy activities are read-only.")
        locked = {
            name: "This field cannot be updated in the current lifecycle phase."
            for name, phase in FIELD_LOCK_PHASES.items()
            if LIFECYCLES.index(current.lifecycle) >= LIFECYCLES.index(phase)
            and getattr(activity, name) != getattr(current, name)
        }
        if locked:
            raise DomainValidationError(locked)
        errors = validate_for_transition(activity, current.lifecycle)
        if errors:
            raise DomainValidationError(errors)
        activity.updated_by = role
        activity.updated_at = utc_now()
        return self.repository.update(activity, expected_version)

    def transition(self, activity_id: str, target: str, role: str) -> MaintenanceActivity:
        require_mature(role)
        activity = self.repository.get(activity_id)
        if activity is None:
            raise KeyError(activity_id)
        if activity.is_legacy:
            raise PermissionDeniedError("Legacy activities are read-only.")
        lifecycle_order = ("IL1.1", "IL1.2", "IL1.3", "IL2", "IL3", "IL4", "IL5")
        current_index = lifecycle_order.index(activity.lifecycle)
        target_index = lifecycle_order.index(target)
        if target_index != current_index + 1:
            raise TransitionError(
                {"lifecycle": "Lifecycle stages must advance sequentially by one stage."}
            )
        if activity.lifecycle == "IL2" and target == "IL3" and activity.complexity == "Complex":
            require_admin(role)
            if activity.prioritization_status != "Prioritized":
                raise TransitionError(
                    {
                        "prioritization_status": (
                            "Complex activities require Admin prioritization before moving to IL3."
                        )
                    }
                )
        errors = validate_for_transition(activity, target)
        if errors:
            raise TransitionError(errors)
        from_lifecycle = activity.lifecycle
        activity.lifecycle = target
        activity.updated_by = role
        activity.updated_at = utc_now()
        activity.lifecycle_history.append(
            LifecycleHistoryEntry(
                from_lifecycle, target, role, utc_now(), f"Moved {from_lifecycle} to {target}"
            )
        )
        return self.repository.update(activity, activity.version)

    def decide_priority(
        self, activity_id: str, decision: str, role: str, comment: str = ""
    ) -> MaintenanceActivity:
        require_admin(role)
        if decision not in ("Backlog", "Prioritized", "Rejected"):
            raise DomainValidationError(
                {"prioritization_status": "Invalid prioritization decision."}
            )
        activity = self.repository.get(activity_id)
        if activity is None:
            raise KeyError(activity_id)
        if activity.is_legacy:
            raise PermissionDeniedError("Legacy activities are read-only.")
        if activity.lifecycle != "IL2":
            raise TransitionError(
                {"lifecycle": "Prioritization decisions are available only in IL2."}
            )
        if decision == "Prioritized":
            errors = validate_for_transition(activity, "IL2")
            if errors:
                raise TransitionError(errors)
        activity.prioritization_status = decision
        activity.updated_by = role
        activity.updated_at = utc_now()
        activity.prioritization_history.append(
            PrioritizationHistoryEntry(decision, role, utc_now(), comment)
        )
        return self.repository.update(activity, activity.version)

    def delete_rejected(self, activity_id: str, role: str) -> None:
        require_admin(role)
        activity = self.repository.get(activity_id)
        if activity is None:
            raise KeyError(activity_id)
        if activity.prioritization_status != "Rejected":
            raise TransitionError(
                {"prioritization_status": "Only rejected Maintenance Activities can be deleted."}
            )
        if activity.is_legacy:
            raise PermissionDeniedError("Legacy activities cannot be deleted.")
        self.repository.delete(activity_id, activity.version)

    def aggregations(self, **filters: str) -> dict[str, dict[str, int]]:
        return self.repository.aggregations(**filters)

    def _next_id(self) -> str:
        existing = [
            int(a.id.split("-")[1])
            for a in self.repository.list()
            if a.id.startswith("MA-") and a.id.split("-")[-1].isdigit()
        ]
        return f"MA-{max(existing, default=100000) + 1}"

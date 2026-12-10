"""Application service: authorization, validation and lifecycle rules."""
from __future__ import annotations

from typing import Any

from .domain import LIFECYCLE_STAGES, PRIORITY_STATUSES, validate_activity
from .mutability_policy import MaintenanceActivityMutabilityPolicy
from .repository_contract import ActivityRepository


class ApiError(Exception):
    def __init__(self, status: int, title: str, detail: str, errors: dict[str, list[str]] | None = None):
        super().__init__(detail)
        self.status = status
        self.title = title
        self.detail = detail
        self.errors = errors or {}


class ActivityService:
    def __init__(self, repository: ActivityRepository, mutability_policy: MaintenanceActivityMutabilityPolicy | None = None):
        self.repository = repository
        self.mutability_policy = mutability_policy or MaintenanceActivityMutabilityPolicy()

    @staticmethod
    def require_role(role: str, permitted: tuple[str, ...]) -> None:
        if role not in permitted:
            raise ApiError(403, "Forbidden", "Your development role is not permitted to perform this action.")

    @staticmethod
    def require_version(expected_version: int | None) -> int:
        if expected_version is None:
            raise ApiError(428, "Precondition required", "Supply the current activity version using If-Match or the version property.")
        return expected_version

    def create(self, body: dict[str, Any], role: str) -> dict[str, Any]:
        self.require_role(role, ("User", "PMT Member", "Admin"))
        activity = {**body, "lifecycle": "IL1", "priority": "Backlog", "source": "Local"}
        errors = validate_activity(activity, creating=True)
        if errors:
            raise ApiError(400, "Validation failed", "One or more activity attributes are invalid.", errors)
        if self.repository.get(activity["id"], include_deleted=True):
            raise ApiError(409, "Activity already exists", "An activity with this ID already exists.")
        return self.repository.create(activity, role)

    def update(self, activity_id: str, patch: dict[str, Any], expected_version: int | None, role: str) -> dict[str, Any]:
        self.require_edit_permission(self._current(activity_id), role)
        version = self.require_version(expected_version)
        current = self._current(activity_id)
        forbidden = {"priority", "lifecycle", "prioritized", "version", "isLegacy", "source"}.intersection(patch)
        if forbidden:
            raise ApiError(400, "Validation failed", "Lifecycle and prioritization must use their dedicated actions.", {key: ["This property cannot be changed through PATCH."] for key in sorted(forbidden)})
        merged = {**current, **patch}
        errors = validate_activity(merged)
        if errors:
            raise ApiError(400, "Validation failed", "One or more activity attributes are invalid.", errors)
        result = self.repository.update(activity_id, patch, version, role)
        if result is None:
            self._raise_conflict(activity_id)
        return result

    def transition(self, activity_id: str, target: str, expected_version: int | None, role: str) -> dict[str, Any]:
        version = self.require_version(expected_version)
        current = self._current(activity_id)
        if not self.mutability_policy.can_transition(current, role, target):
            if role not in ("PMT Member", "Admin"):
                self.require_role(role, ("PMT Member", "Admin"))
            if current["legacy"] and self.mutability_policy.mode != "demo":
                raise ApiError(403, "Legacy activity is read-only", "Imported legacy activities cannot be matured outside Demo mode.")
            if current["lifecycle"] == "IL2" and target == "IL3" and role != "Admin":
                self.require_role(role, ("Admin",))
            raise ApiError(403, "Forbidden", "This actor cannot transition the activity in the current mode.")
        if target not in LIFECYCLE_STAGES or LIFECYCLE_STAGES.index(target) != LIFECYCLE_STAGES.index(current["lifecycle"]) + 1:
            raise ApiError(400, "Invalid lifecycle transition", "Activities must move exactly one lifecycle stage at a time.", {"targetLifecycle": ["The requested transition skips a stage or is invalid."]})
        if current["lifecycle"] == "IL2" and target == "IL3":
            self.require_role(role, ("Admin",))
            if current["priority"] != "Prioritized":
                raise ApiError(409, "Prioritization required", "An Admin must prioritize the IL2 activity before it can move to IL3.")
        errors = validate_activity(current, stage=int(current["lifecycle"][-1]))
        if errors:
            raise ApiError(400, "Validation failed", "Complete the mandatory information before advancing.", errors)
        result = self.repository.transition(activity_id, target, version, role)
        if result is None:
            self._raise_conflict(activity_id)
        return result

    def priority_decision(self, activity_id: str, decision: str, expected_version: int | None, role: str, comment: str = "") -> dict[str, Any]:
        self.require_role(role, ("Admin",))
        version = self.require_version(expected_version)
        current = self._current(activity_id)
        if current["lifecycle"] != "IL2":
            raise ApiError(409, "Invalid prioritization stage", "Only IL2 activities can receive a prioritization decision.")
        if not self.mutability_policy.can_prioritize(current, role):
            raise ApiError(403, "Legacy activity is read-only", "Imported legacy activities can only be prioritized in Demo mode.")
        if decision not in PRIORITY_STATUSES:
            raise ApiError(400, "Validation failed", "Choose Backlog, Prioritized or Rejected.", {"decision": ["The decision value is invalid."]})
        if decision == "Prioritized":
            errors = validate_activity(current, stage=2)
            if errors:
                raise ApiError(400, "Validation failed", "Complete the mandatory information before prioritization.", errors)
        result = self.repository.set_priority(activity_id, decision, version, role, comment)
        if result is None:
            self._raise_conflict(activity_id)
        return result

    def delete(self, activity_id: str, expected_version: int | None, role: str) -> None:
        self.require_role(role, ("Admin",))
        version = self.require_version(expected_version)
        current = self._current(activity_id)
        if current["priority"] != "Rejected":
            raise ApiError(409, "Activity cannot be deleted", "Only rejected local activities may be deleted.")
        if not self.mutability_policy.can_delete(current, role):
            raise ApiError(403, "Legacy activity is read-only", "Imported legacy activities can only be deleted in Demo mode.")
        if not self.repository.soft_delete(activity_id, version, role):
            self._raise_conflict(activity_id)

    def require_edit_permission(self, activity: dict[str, Any], role: str) -> None:
        if role not in ("PMT Member", "Admin"):
            self.require_role(role, ("PMT Member", "Admin"))
        if not self.mutability_policy.can_edit(activity, role):
            raise ApiError(403, "Legacy activity is read-only", "Imported legacy activities can only be edited in Demo mode.")

    def _current(self, activity_id: str) -> dict[str, Any]:
        activity = self.repository.get(activity_id)
        if activity is None:
            raise ApiError(404, "Activity not found", "No active maintenance activity has this ID.")
        return activity

    def _raise_conflict(self, activity_id: str) -> None:
        current = self.repository.get(activity_id)
        if current is None:
            raise ApiError(404, "Activity not found", "No active maintenance activity has this ID.")
        raise ApiError(409, "Concurrency conflict", f"The activity has changed. Its latest version is {current['version']}; reload before retrying.")

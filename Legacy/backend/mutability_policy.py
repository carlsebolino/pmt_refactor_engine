"""Central role and source-origin mutability policy."""
from __future__ import annotations

from typing import Any


class MaintenanceActivityMutabilityPolicy:
    def __init__(self, mode: str = "api"):
        self.mode = mode.lower()

    def can_edit(self, activity: dict[str, Any], actor: str, environment: str | None = None) -> bool:
        mode = (environment or self.mode).lower()
        origin_mutable = mode == "demo" or not activity.get("legacy", False)
        return actor in {"PMT Member", "Admin"} and origin_mutable

    def can_transition(self, activity: dict[str, Any], actor: str, target_lifecycle: str, environment: str | None = None) -> bool:
        mode = (environment or self.mode).lower()
        origin_mutable = mode == "demo" or not activity.get("legacy", False)
        if actor not in {"PMT Member", "Admin"} or not origin_mutable:
            return False
        return not (activity.get("lifecycle") == "IL2" and target_lifecycle == "IL3" and actor != "Admin")

    def can_prioritize(self, activity: dict[str, Any], actor: str, environment: str | None = None) -> bool:
        mode = (environment or self.mode).lower()
        origin_mutable = mode == "demo" or not activity.get("legacy", False)
        return actor == "Admin" and activity.get("lifecycle") == "IL2" and origin_mutable

    def can_delete(self, activity: dict[str, Any], actor: str, environment: str | None = None) -> bool:
        mode = (environment or self.mode).lower()
        origin_mutable = mode == "demo" or not activity.get("legacy", False)
        return actor == "Admin" and activity.get("priority") == "Rejected" and origin_mutable

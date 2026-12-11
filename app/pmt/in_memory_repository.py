from copy import deepcopy

from app.pmt.domain import DomainValidationError, MaintenanceActivity
from app.pmt.repositories import FilterValue, MaintenanceActivityRepository


def filter_values(value: FilterValue) -> list[str]:
    values = [value] if isinstance(value, str) else value
    return [item.strip().casefold() for item in values if item.strip()]


class InMemoryMaintenanceActivityRepository(MaintenanceActivityRepository):
    def __init__(self, seed: list[MaintenanceActivity]):
        self._activities = {activity.id: deepcopy(activity) for activity in seed}

    def list(self, **filters: FilterValue) -> list[MaintenanceActivity]:
        activities = list(self._activities.values())

        def text(name: str) -> str:
            value = filters.get(name, "")
            return value.strip().casefold() if isinstance(value, str) else ""

        search = text("search")
        lifecycle = filters.get("lifecycle") or ""
        priority = filters.get("priority") or ""
        initiating_function = filters.get("initiating_function") or ""
        activity_status = filters.get("activity_status") or ""
        complexity = filters.get("complexity") or ""
        if search:
            search_fields = filter_values(filters.get("search_fields", [])) or [
                "id",
                "title",
                "description",
            ]
            activities = [
                a
                for a in activities
                if any(
                    search in getattr(a, name).casefold()
                    for name in search_fields
                    if name in {"id", "title", "description"}
                )
            ]
        if lifecycle:
            activities = [a for a in activities if a.lifecycle == lifecycle]
        if priority:
            activities = [
                a for a in activities if (a.prioritization_status or "Backlog") == priority
            ]
        if initiating_function:
            activities = [a for a in activities if a.initiating_function == initiating_function]
        if activity_status:
            activities = [a for a in activities if a.activity_status == activity_status]
        if complexity:
            activities = [a for a in activities if a.complexity == complexity]

        exact_filters = {
            "id": lambda a: a.id,
            "title": lambda a: a.title,
            "purchasing_function": lambda a: a.purchasing_function,
            "category_manager": lambda a: a.category_manager,
            "driver": lambda a: a.activity_driver,
        }
        for key, getter in exact_filters.items():
            value = text(key)
            if value:
                activities = [a for a in activities if value in getter(a).lower()]

        product_numbers = (filters.get("product_numbers") or "").strip().lower()
        if product_numbers:
            activities = [
                a
                for a in activities
                if any(product_numbers in value.lower() for value in a.affected_product_numbers)
            ]

        selections = {
            "functions": lambda a: a.functions_involved,
            "divisions": lambda a: a.divisions_involved,
            "pmts": lambda a: a.pmts_involved,
            "product_lines": lambda a: a.product_lines_involved,
            "purpose1": lambda a: [a.purpose_level_1],
            "purpose2": lambda a: [a.purpose_level_2],
        }
        for key, getter in selections.items():
            selected = set(filter_values(filters.get(key, [])))
            if selected:
                activities = [
                    activity
                    for activity in activities
                    if selected.intersection(value.strip().casefold() for value in getter(activity))
                ]

        return [deepcopy(a) for a in sorted(activities, key=lambda item: item.id)]

    def get(self, activity_id: str) -> MaintenanceActivity | None:
        activity = self._activities.get(activity_id)
        return deepcopy(activity) if activity else None

    def create(self, activity: MaintenanceActivity) -> MaintenanceActivity:
        if activity.id in self._activities:
            raise DomainValidationError({"id": "The Maintenance Activity ID already exists."})
        stored = deepcopy(activity)
        stored.version = 1
        self._activities[stored.id] = stored
        return deepcopy(stored)

    def update(self, activity: MaintenanceActivity, expected_version: int) -> MaintenanceActivity:
        current = self._activities.get(activity.id)
        if current is None:
            return None
        if current.version != expected_version:
            raise DomainValidationError(
                {"version": "The Maintenance Activity changed. Reload it and try again."}
            )
        stored = deepcopy(activity)
        stored.version = current.version + 1
        self._activities[stored.id] = stored
        return deepcopy(stored)

    def delete(self, activity_id: str, expected_version: int) -> None:
        current = self._activities.get(activity_id)
        if current is None:
            raise KeyError(activity_id)
        if current.version != expected_version:
            raise DomainValidationError(
                {"version": "The Maintenance Activity changed. Reload it and try again."}
            )
        del self._activities[activity_id]

    def aggregations(self, **filters: FilterValue) -> dict[str, dict[str, int]]:
        activities = self.list(**filters)

        def counts(field_name: str) -> dict[str, int]:
            values: dict[str, int] = {}
            for activity in activities:
                value = getattr(activity, field_name) or "Unknown"
                values[value] = values.get(value, 0) + 1
            return dict(sorted(values.items()))

        return {
            "lifecycle": counts("lifecycle"),
            "status": counts("activity_status"),
            "function": counts("initiating_function"),
            "purpose": counts("purpose_level_1"),
        }

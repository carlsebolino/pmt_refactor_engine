from abc import ABC, abstractmethod

from app.pmt.domain import MaintenanceActivity

FilterValue = str | list[str]


class MaintenanceActivityRepository(ABC):
    @abstractmethod
    def list(self, **filters: FilterValue) -> list[MaintenanceActivity]: ...

    @abstractmethod
    def get(self, activity_id: str) -> MaintenanceActivity | None: ...

    @abstractmethod
    def create(self, activity: MaintenanceActivity) -> MaintenanceActivity: ...

    @abstractmethod
    def update(
        self, activity: MaintenanceActivity, expected_version: int
    ) -> MaintenanceActivity: ...

    @abstractmethod
    def delete(self, activity_id: str, expected_version: int) -> None: ...

    @abstractmethod
    def aggregations(self, **filters: FilterValue) -> dict[str, dict[str, int]]: ...

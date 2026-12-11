"""SQLite persistence adapter. All SQL is kept behind this repository."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .domain import FIELD_TO_COLUMN, MULTI_FIELDS, split_values, to_ui

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = Path(__file__).resolve().parent / "migrations"


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class SqliteActivityRepository:
    def __init__(self, path: str | Path | None = None):
        database_path = path or os.environ.get("SQLITE_DATABASE_PATH")
        if not database_path:
            raise RuntimeError("An explicit SQLite database path is required.")
        self.path = Path(database_path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level="DEFERRED", factory=ClosingConnection)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def migrate(self) -> None:
        with self.connect() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS SchemaMigrations (MigrationId TEXT PRIMARY KEY, AppliedAtUtc TEXT NOT NULL)")
            applied = {row[0] for row in connection.execute("SELECT MigrationId FROM SchemaMigrations")}
            for path in sorted(MIGRATIONS.glob("*.sql")):
                if path.name in applied:
                    continue
                script = path.read_text(encoding="utf-8")
                connection.executescript("BEGIN IMMEDIATE;\n" + script + f"\nINSERT INTO SchemaMigrations(MigrationId, AppliedAtUtc) VALUES ('{path.name}', '{utc_now()}');\nCOMMIT;")

    @staticmethod
    def _row_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
        return dict(row) if row else None

    def _related(self, connection: sqlite3.Connection, activity_id: str) -> dict[str, list[str]]:
        specs = {
            "productNumbers": ("MaintenanceActivityProductNumbers", "ProductNumber"),
            "functions": ("MaintenanceActivityFunctions", "FunctionName"),
            "divisions": ("MaintenanceActivityDivisions", "DivisionName"),
            "pmts": ("MaintenanceActivityPmts", "PmtName"),
            "productLines": ("MaintenanceActivityProductLines", "ProductLine"),
        }
        related = {key: [row[0] for row in connection.execute(f"SELECT {column} FROM {table} WHERE MaintenanceActivityId = ? ORDER BY rowid", (activity_id,))] for key, (table, column) in specs.items()}
        related["peopleRoles"] = [row[0] for row in connection.execute("SELECT RoleName FROM MaintenanceActivityPeopleRoles WHERE MaintenanceActivityId = ? ORDER BY Id", (activity_id,))]
        return related

    def get(self, activity_id: str, include_deleted: bool = False) -> dict[str, Any] | None:
        with self.connect() as connection:
            query = "SELECT * FROM MaintenanceActivities WHERE Id = ?"
            if not include_deleted:
                query += " AND IsDeleted = 0"
            row = connection.execute(query, (activity_id,)).fetchone()
            if not row:
                return None
            return to_ui(dict(row), self._related(connection, activity_id))

    def list(self, query: dict[str, str]) -> tuple[list[dict[str, Any]], int]:
        clauses = ["a.IsDeleted = 0"]
        params: list[Any] = []
        text = query.get("search", "").strip()
        if text:
            clauses.append("(a.Id LIKE ? OR a.Title LIKE ? OR a.Description LIKE ?)")
            params.extend([f"%{text}%"] * 3)
        mappings = {"lifecycle": "a.Lifecycle", "function": "a.InitiatingFunction", "activityStatus": "a.ActivityStatus", "priority": "a.PrioritizationStatus", "source": "a.Source"}
        for key, column in mappings.items():
            if query.get(key):
                clauses.append(f"{column} = ?")
                params.append(query[key])
        if query.get("legacy") in ("true", "false"):
            clauses.append("a.IsLegacy = ?")
            params.append(1 if query["legacy"] == "true" else 0)
        where = " AND ".join(clauses)
        order_key = query.get("sort", "updatedAtUtc")
        order_columns = {"id": "a.Id", "title": "a.Title", "lifecycle": "a.Lifecycle", "priority": "a.PrioritizationStatus", "updatedAtUtc": "a.UpdatedAtUtc"}
        order = order_columns.get(order_key, "a.UpdatedAtUtc")
        direction = "ASC" if query.get("direction", "desc").lower() == "asc" else "DESC"
        page = max(1, int(query.get("page", "1")))
        page_size = min(200, max(1, int(query.get("pageSize", "50"))))
        with self.connect() as connection:
            total = connection.execute(f"SELECT COUNT(*) FROM MaintenanceActivities a WHERE {where}", params).fetchone()[0]
            rows = connection.execute(f"SELECT a.* FROM MaintenanceActivities a WHERE {where} ORDER BY {order} {direction} LIMIT ? OFFSET ?", [*params, page_size, (page - 1) * page_size]).fetchall()
            records = [to_ui(dict(row), self._related(connection, row["Id"])) for row in rows]
        return records, total

    def _store_related(self, connection: sqlite3.Connection, activity_id: str, activity: dict[str, Any]) -> None:
        for key, table in MULTI_FIELDS.items():
            columns = {"productNumbers": "ProductNumber", "functions": "FunctionName", "divisions": "DivisionName", "pmts": "PmtName", "productLines": "ProductLine"}
            column = columns[key]
            connection.execute(f"DELETE FROM {table} WHERE MaintenanceActivityId = ?", (activity_id,))
            values = activity.get(key)
            if key == "productNumbers" and not values:
                values = activity.get("scope")
            connection.executemany(f"INSERT INTO {table}(MaintenanceActivityId, {column}) VALUES (?, ?)", [(activity_id, value) for value in split_values(values)])

    def _store_reference_snapshots(self, connection: sqlite3.Connection, activity_id: str, activity: dict[str, Any]) -> None:
        now = utc_now()
        values = [
            ("PurposeLevel1", activity.get("purpose1")), ("PurposeLevel2", activity.get("purpose2")),
            ("InitiatingFunction", activity.get("function")), ("CapexOwner", activity.get("capexOwner")),
        ]
        for field in ("productNumbers", "functions", "divisions", "pmts", "productLines"):
            source = activity.get(field) or (activity.get("scope") if field == "productNumbers" else None)
            values.extend((field, value) for value in split_values(source))
        connection.executemany(
            "INSERT OR IGNORE INTO MaintenanceActivityReferenceSnapshots(MaintenanceActivityId, ReferenceType, ReferenceKey, DisplayName, CapturedAtUtc) VALUES (?,?,?,?,?)",
            [(activity_id, kind, str(value), str(value), now) for kind, value in values if value not in (None, "")],
        )

    @staticmethod
    def _values(activity: dict[str, Any]) -> dict[str, Any]:
        values = {column: activity.get(key, "") for key, column in FIELD_TO_COLUMN.items() if key != "id"}
        for key in ("saving", "pctm", "revenue", "capex", "opex", "coh"):
            raw = activity.get(key)
            values[FIELD_TO_COLUMN[key]] = None if raw in (None, "") else float(raw)
        values["Lifecycle"] = activity.get("lifecycle", "IL1")
        values["PrioritizationStatus"] = activity.get("priority") or "Backlog"
        values["ActivityStatus"] = activity.get("activityStatus") or "Not started"
        values["ResponsiblePMT"] = split_values(activity.get("pmts"))[0] if split_values(activity.get("pmts")) else ""
        return values

    def create(self, activity: dict[str, Any], actor: str, source: str = "Local", is_legacy: bool = False, import_id: int | None = None, row_number: int | None = None) -> dict[str, Any]:
        values = self._values(activity)
        now = utc_now()
        columns = list(values) + ["Id", "CreatedAtUtc", "CreatedBy", "UpdatedAtUtc", "UpdatedBy", "Version", "Source", "IsLegacy", "LegacyImportId", "LegacyRowNumber"]
        data = [*values.values(), activity["id"], now, actor, now, actor, 1, source, int(is_legacy), import_id, row_number]
        placeholders = ",".join("?" for _ in columns)
        with self.connect() as connection:
            connection.execute(f"INSERT INTO MaintenanceActivities ({','.join(columns)}) VALUES ({placeholders})", data)
            self._store_related(connection, activity["id"], activity)
            self._store_reference_snapshots(connection, activity["id"], activity)
            for role in split_values(activity.get("peopleRoles")):
                connection.execute("INSERT OR IGNORE INTO MaintenanceActivityPeopleRoles(MaintenanceActivityId, RoleName) VALUES (?,?)", (activity["id"], role))
            connection.execute("INSERT INTO MaintenanceActivityLifecycleHistory(MaintenanceActivityId, FromLifecycle, ToLifecycle, ChangedAtUtc, ChangedBy, Version) VALUES (?,?,?,?,?,1)", (activity["id"], "", values["Lifecycle"], now, actor))
        return self.get(activity["id"])

    def update(self, activity_id: str, patch: dict[str, Any], expected_version: int, actor: str) -> dict[str, Any] | None:
        current = self.get(activity_id)
        if not current:
            return None
        merged = {**current, **patch}
        values = self._values(merged)
        scalar_columns = [column for column in values if column != "PrioritizationStatus"]
        assignments = ",".join(f"{column} = ?" for column in scalar_columns)
        now = utc_now()
        with self.connect() as connection:
            cursor = connection.execute(f"UPDATE MaintenanceActivities SET {assignments}, UpdatedAtUtc = ?, UpdatedBy = ?, Version = Version + 1 WHERE Id = ? AND Version = ? AND IsDeleted = 0", [*[values[column] for column in scalar_columns], now, actor, activity_id, expected_version])
            if cursor.rowcount != 1:
                return None
            self._store_related(connection, activity_id, merged)
            connection.execute("DELETE FROM MaintenanceActivityPeopleRoles WHERE MaintenanceActivityId = ?", (activity_id,))
            connection.executemany("INSERT INTO MaintenanceActivityPeopleRoles(MaintenanceActivityId, RoleName) VALUES (?,?)", [(activity_id, role) for role in split_values(merged.get("peopleRoles"))])
        return self.get(activity_id)

    def set_priority(self, activity_id: str, decision: str, expected_version: int, actor: str, comment: str = "") -> dict[str, Any] | None:
        now = utc_now()
        with self.connect() as connection:
            cursor = connection.execute("UPDATE MaintenanceActivities SET PrioritizationStatus = ?, UpdatedAtUtc = ?, UpdatedBy = ?, Version = Version + 1 WHERE Id = ? AND Version = ? AND Lifecycle = 'IL2' AND IsDeleted = 0", (decision, now, actor, activity_id, expected_version))
            if cursor.rowcount != 1:
                return None
            version = expected_version + 1
            connection.execute("INSERT INTO MaintenanceActivityPriorityHistory(MaintenanceActivityId, PrioritizationStatus, Decision, Comment, DecidedAtUtc, DecidedBy, Version) VALUES (?,?,?,?,?,?,?)", (activity_id, decision, decision, comment, now, actor, version))
        return self.get(activity_id)

    def transition(self, activity_id: str, target: str, expected_version: int, actor: str) -> dict[str, Any] | None:
        current = self.get(activity_id)
        if not current:
            return None
        now = utc_now()
        with self.connect() as connection:
            cursor = connection.execute("UPDATE MaintenanceActivities SET Lifecycle = ?, UpdatedAtUtc = ?, UpdatedBy = ?, Version = Version + 1 WHERE Id = ? AND Version = ? AND Lifecycle = ? AND IsDeleted = 0", (target, now, actor, activity_id, expected_version, current["lifecycle"]))
            if cursor.rowcount != 1:
                return None
            connection.execute("INSERT INTO MaintenanceActivityLifecycleHistory(MaintenanceActivityId, FromLifecycle, ToLifecycle, ChangedAtUtc, ChangedBy, Version) VALUES (?,?,?,?,?,?)", (activity_id, current["lifecycle"], target, now, actor, expected_version + 1))
        return self.get(activity_id)

    def soft_delete(self, activity_id: str, expected_version: int, actor: str) -> bool:
        with self.connect() as connection:
            cursor = connection.execute("UPDATE MaintenanceActivities SET IsDeleted = 1, UpdatedAtUtc = ?, UpdatedBy = ?, Version = Version + 1 WHERE Id = ? AND Version = ? AND PrioritizationStatus = 'Rejected' AND IsDeleted = 0", (utc_now(), actor, activity_id, expected_version))
            return cursor.rowcount == 1

    def add_import(self, filename: str, actor: str) -> int:
        with self.connect() as connection:
            cursor = connection.execute("INSERT INTO LegacyImports(SourceFileName, StartedAtUtc, InitiatedBy) VALUES (?,?,?)", (filename, utc_now(), actor))
            return int(cursor.lastrowid)

    def finish_import(self, import_id: int, row_count: int, imported: int, skipped: int, failed: int) -> None:
        with self.connect() as connection:
            connection.execute("UPDATE LegacyImports SET CompletedAtUtc = ?, RowCount = ?, ImportedCount = ?, SkippedCount = ?, FailedCount = ?, Status = ? WHERE Id = ?", (utc_now(), row_count, imported, skipped, failed, "CompletedWithErrors" if failed else "Completed", import_id))

    def import_row(self, import_id: int, row_number: int, activity_id: str, outcome: str, error: str, raw: dict[str, Any]) -> None:
        with self.connect() as connection:
            connection.execute("INSERT INTO LegacyImportRows(LegacyImportId, RowNumber, ActivityId, Outcome, Error, RawDataJson) VALUES (?,?,?,?,?,?)", (import_id, row_number, activity_id, outcome, error, json.dumps(raw, ensure_ascii=False, default=str)))

    def get_import(self, import_id: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM LegacyImports WHERE Id = ?", (import_id,)).fetchone()
            if not row:
                return None
            result = dict(row)
            result["rows"] = [dict(item) for item in connection.execute("SELECT * FROM LegacyImportRows WHERE LegacyImportId = ? ORDER BY RowNumber", (import_id,))]
            return result

    def save_local_migration(self, result: dict[str, Any], actor: str) -> None:
        now = utc_now()
        with self.connect() as connection:
            connection.execute("INSERT INTO LocalStorageMigrations(MigrationId, StartedAtUtc, CompletedAtUtc, InitiatedBy, RowCount, ImportedCount, SkippedCount, FailedCount, ResultsJson) VALUES (?,?,?,?,?,?,?,?,?)", (result["migrationId"], now, now, actor, result["rowCount"], result["importedCount"], result["skippedCount"], result["failedCount"], json.dumps(result, ensure_ascii=False)))

    def get_local_migration(self, migration_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT ResultsJson FROM LocalStorageMigrations WHERE MigrationId = ?", (migration_id,)).fetchone()
            return json.loads(row[0]) if row else None

    def history(self, activity_id: str) -> dict[str, list[dict[str, Any]]]:
        with self.connect() as connection:
            lifecycle = [dict(row) for row in connection.execute("SELECT * FROM MaintenanceActivityLifecycleHistory WHERE MaintenanceActivityId = ? ORDER BY ChangedAtUtc", (activity_id,))]
            priority = [dict(row) for row in connection.execute("SELECT * FROM MaintenanceActivityPriorityHistory WHERE MaintenanceActivityId = ? ORDER BY DecidedAtUtc", (activity_id,))]
            return {"lifecycle": lifecycle, "priority": priority}

    def attachments(self, activity_id: str) -> list[dict[str, Any]]:
        with self.connect() as connection:
            return [dict(row) for row in connection.execute("SELECT * FROM MaintenanceActivityAttachments WHERE MaintenanceActivityId = ? ORDER BY CreatedAtUtc", (activity_id,))]

    def add_attachment(self, activity_id: str, metadata: dict[str, Any], actor: str, expected_version: int) -> dict[str, Any] | None:
        attachment_id = metadata.get("id") or f"ATT-{int(datetime.now().timestamp() * 1000)}"
        now = utc_now()
        with self.connect() as connection:
            cursor = connection.execute("UPDATE MaintenanceActivities SET UpdatedAtUtc = ?, UpdatedBy = ?, Version = Version + 1 WHERE Id = ? AND Version = ? AND IsDeleted = 0", (now, actor, activity_id, expected_version))
            if cursor.rowcount != 1:
                return None
            connection.execute("INSERT INTO MaintenanceActivityAttachments(Id, MaintenanceActivityId, FileName, ContentType, FileReference, IsBusinessCase, CreatedAtUtc, CreatedBy) VALUES (?,?,?,?,?,?,?,?)", (attachment_id, activity_id, metadata["fileName"], metadata.get("contentType", ""), metadata.get("fileReference", ""), int(bool(metadata.get("isBusinessCase"))), now, actor))
        attachment = next(item for item in self.attachments(activity_id) if item["Id"] == attachment_id)
        attachment["version"] = expected_version + 1
        return attachment

    def remove_attachment(self, activity_id: str, attachment_id: str, expected_version: int, actor: str) -> tuple[bool, bool]:
        with self.connect() as connection:
            exists = connection.execute("SELECT 1 FROM MaintenanceActivityAttachments WHERE MaintenanceActivityId = ? AND Id = ?", (activity_id, attachment_id)).fetchone()
            if not exists:
                return False, False
            cursor = connection.execute("UPDATE MaintenanceActivities SET UpdatedAtUtc = ?, UpdatedBy = ?, Version = Version + 1 WHERE Id = ? AND Version = ? AND IsDeleted = 0", (utc_now(), actor, activity_id, expected_version))
            if cursor.rowcount != 1:
                return True, False
            connection.execute("DELETE FROM MaintenanceActivityAttachments WHERE MaintenanceActivityId = ? AND Id = ?", (activity_id, attachment_id))
            return True, True

    def health(self) -> dict[str, Any]:
        with self.connect() as connection:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            foreign_keys = connection.execute("PRAGMA foreign_key_check").fetchall()
            migration_count = connection.execute("SELECT COUNT(*) FROM SchemaMigrations").fetchone()[0]
        return {"database": "sqlite", "integrity": integrity, "foreignKeyErrors": len(foreign_keys), "migrations": migration_count}

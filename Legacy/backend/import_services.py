"""Explicit Excel and browser-localStorage migration application services."""
from __future__ import annotations

import base64
import json
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

from .domain import COMPLEXITIES, FUNCTIONS, PURPOSES, validate_activity
from .repository_contract import ActivityRepository
from .services import ApiError


def normalize_header(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


def _column_number(reference: str) -> int:
    letters = re.match(r"[A-Z]+", reference.upper())
    number = 0
    for char in letters.group(0) if letters else "":
        number = number * 26 + ord(char) - 64
    return number - 1


def read_first_worksheet(content: bytes) -> list[dict[str, Any]]:
    """Read an .xlsx first worksheet with standard-library ZIP/XML parsers."""
    with zipfile.ZipFile(BytesIO(content)) as archive:
        names = set(archive.namelist())
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
        sheets = workbook.find("m:sheets", ns)
        if sheets is None or not list(sheets):
            raise ValueError("Workbook has no worksheets.")
        first = list(sheets)[0]
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        target = next(item.attrib["Target"] for item in relationships if item.attrib.get("Id") == first.attrib[f"{{{ns['r']}}}id"])
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = ["".join(text.text or "" for text in item.findall(".//m:t", ns)) for item in shared_root.findall("m:si", ns)]
        sheet = ET.fromstring(archive.read(target))
        all_rows: list[list[Any]] = []
        for row in sheet.findall(".//m:sheetData/m:row", ns):
            values: list[Any] = []
            for cell in row.findall("m:c", ns):
                index = _column_number(cell.attrib.get("r", "A1"))
                while len(values) <= index:
                    values.append("")
                kind = cell.attrib.get("t", "")
                value_node = cell.find("m:v", ns)
                value: Any = "" if value_node is None else value_node.text or ""
                if kind == "s" and value != "":
                    value = shared[int(value)]
                elif kind == "inlineStr":
                    value = "".join(text.text or "" for text in cell.findall(".//m:t", ns))
                values[index] = value
            all_rows.append(values)
        if not all_rows:
            return []
        headers = [str(value or "").strip() for value in all_rows[0]]
        return [
            {headers[index]: row[index] if index < len(row) else "" for index in range(len(headers)) if headers[index]}
            for row in all_rows[1:]
            if any(str(value or "").strip() for value in row)
        ]


def _excel_date(value: Any) -> str:
    if value in (None, ""):
        return ""
    text = str(value).strip()
    try:
        serial = float(text)
        if 20000 < serial < 80000:
            return (datetime(1899, 12, 30) + timedelta(days=serial)).date().isoformat()
    except ValueError:
        pass
    return text


def map_legacy_row(row: dict[str, Any], row_number: int) -> dict[str, Any]:
    normalized = {normalize_header(key): value for key, value in row.items()}

    def get(*names: str, default: Any = "") -> Any:
        for name in names:
            value = normalized.get(normalize_header(name))
            if value not in (None, ""):
                return value
        return default

    raw_stage = str(get("Activity state", "Lifecycle Phase", "Lifecycle", "Activity Progress")).upper()
    stage_match = re.search(r"IL[1-5]", raw_stage)
    raw_priority = str(get("PMT Priority", "Priority")).strip()
    if re.search(r"reject|denied", raw_priority, re.I):
        priority = "Rejected"
    elif re.search(r"prioritized", raw_priority, re.I) and not re.search(r"not prioritized", raw_priority, re.I):
        priority = "Prioritized"
    else:
        priority = "Backlog"
    raw_id = get("ID", "PMT ID", "SAM ID", "Activity ID")
    activity_id = str(raw_id).strip() if raw_id not in (None, "") else f"LEG-{row_number}"

    def number(*names: str) -> Any:
        value = get(*names)
        if value in (None, ""):
            return None
        try:
            return float(str(value).replace(",", ""))
        except ValueError:
            return None

    return {
        "id": activity_id, "title": str(get("Title", default="Untitled activity")).strip() or "Untitled activity",
        "description": str(get("Description")), "complexity": str(get("Complexity")),
        "lifecycle": stage_match.group(0) if stage_match else "IL1", "priority": priority,
        "activityStatus": str(get("Activity status", "Activity Progress", default="Not specified")),
        "purpose1": str(get("Activity type lvl1", "Activity Type Level 1", "Purpose Level 1")),
        "purpose2": str(get("Activity type lvl2", "Activity Type Level 2", "Purchasing Category", "Purpose Level 2")),
        "function": str(get("Initiating function", "Initiating Function")),
        "toolLink": str(get("Link to functional tool", "Functional tool")),
        "scope": str(get("Scope", "Part Numbers", "Product Numbers")),
        "productNumbers": str(get("Part Numbers", "Product Numbers", "Scope")),
        "saving": number("Estimated saving (Runrate)", "Estimated Saving", "Estimated Savings"),
        "pctm": number("PCTM impacted"), "revenue": number("Revenue impacted"),
        "capex": number("CAPEX"), "opex": number("OPEX"), "coh": number("Cost of Hours (CoH)"),
        "capexOwner": str(get("CAPEX owner", "CAPEX Owner")),
        "initiator": str(get("Activity initiator", "Activity Initiator")),
        "driver": str(get("Activity driver", "Responsible Category Manager")),
        "requestedDate": _excel_date(get("Requested completion date", "Completion Date Requested")),
        "plannedStart": _excel_date(get("Planned start date")),
        "plannedCompletion": _excel_date(get("Planned completion date", "Completion Date Committed")),
        "financialImpactDate": _excel_date(get("Financial impact date", "Financial Impact Date")),
        "statusComments": str(get("Activity status comments", "Status comments")),
        "financeApproval": str(get("Finance approval", "Finance Approval", "Finance Approved")),
        "functions": str(get("Function(s) involved", "Functions Involved Level 2")),
        "divisions": str(get("Division(s) involved", "Divisions involved")),
        "pmts": str(get("PMT(s) involved", "PMT")),
        "productLines": str(get("Product line(s) involved", "Product Line")),
        "activityDriver": str(get("Activity driver")),
        "categoryManager": str(get("Responsible Category Manager")),
        "purchasingFunction": str(get("Purchasing Function")),
        "functionsLevel1": str(get("Functions Involved Level 1")),
        "activityState": raw_stage, "source": "LegacyExcel", "legacy": True,
    }


class LegacyExcelImportService:
    def __init__(self, repository: ActivityRepository):
        self.repository = repository

    def import_workbook(self, body: dict[str, Any], actor: str) -> dict[str, Any]:
        if actor != "Admin":
            raise ApiError(403, "Forbidden", "Only Admin can import legacy Excel data.")
        filename = str(body.get("fileName", "legacy.xlsx"))
        try:
            content = base64.b64decode(body.get("contentBase64", ""), validate=True)
        except (ValueError, TypeError) as error:
            raise ApiError(400, "Invalid workbook", "Send a base64-encoded .xlsx file.") from error
        try:
            rows = read_first_worksheet(content)
        except (zipfile.BadZipFile, KeyError, ValueError, ET.ParseError) as error:
            raise ApiError(400, "Invalid workbook", "The uploaded file is not a readable .xlsx workbook.") from error
        import_id = self.repository.add_import(Path(filename).name, actor)
        imported = skipped = failed = 0
        for number, row in enumerate(rows, start=2):
            mapped = map_legacy_row(row, number)
            activity_id = mapped["id"]
            existing = self.repository.get(activity_id, include_deleted=True)
            if existing:
                outcome = "Skipped" if existing.get("legacy") else "Failed"
                message = "Legacy ID already exists; first imported occurrence remains the operational snapshot, and this full source row is retained in LegacyImportRows." if outcome == "Skipped" else "ID is already used by a local activity; no data was overwritten."
                if outcome == "Skipped":
                    skipped += 1
                else:
                    failed += 1
                self.repository.import_row(import_id, number, activity_id, outcome, message, row)
                continue
            warnings = self._reference_warnings(mapped)
            try:
                created = self.repository.create(mapped, actor, source="LegacyExcel", is_legacy=True, import_id=import_id, row_number=number)
                imported += 1
                outcome = "ImportedWithWarnings" if warnings else "Imported"
                self.repository.import_row(import_id, number, created["id"], outcome, json.dumps(warnings, ensure_ascii=False) if warnings else "", row)
            except Exception as error:
                failed += 1
                self.repository.import_row(import_id, number, activity_id, "Failed", str(error), row)
        self.repository.finish_import(import_id, len(rows), imported, skipped, failed)
        return self.repository.get_import(import_id)

    @staticmethod
    def _reference_warnings(activity: dict[str, Any]) -> dict[str, list[str]]:
        warnings: dict[str, list[str]] = {}
        purpose1, purpose2, function = activity.get("purpose1"), activity.get("purpose2"), activity.get("function")
        if purpose1 and purpose1 not in PURPOSES:
            warnings["purpose1"] = [f"Legacy value '{purpose1}' is outside current classifications; source value was preserved."]
        if purpose2 and purpose2 not in PURPOSES.get(purpose1, []):
            warnings["purpose2"] = [f"Legacy value '{purpose2}' is outside the current Level 2 list; source value was preserved."]
        if function and function not in FUNCTIONS:
            warnings["function"] = [f"Legacy value '{function}' is outside current function options; source value was preserved."]
        complexity = activity.get("complexity")
        if complexity and complexity not in COMPLEXITIES:
            warnings["complexity"] = [f"Legacy value '{complexity}' is outside current complexity options; source value was preserved."]
        return warnings


class LocalStorageMigrationService:
    LIST_FIELDS = {"functions", "divisions", "pmts", "productLines", "productNumbers"}
    NUMBER_FIELDS = {"saving", "pctm", "revenue", "capex", "opex", "coh"}
    COMPARED_FIELDS = ("id", "title", "description", "complexity", "lifecycle", "priority", "activityStatus", "purpose1", "purpose2", "function", "toolLink", "scope", "saving", "pctm", "revenue", "capex", "opex", "coh", "capexOwner", "initiator", "driver", "requestedDate", "plannedStart", "plannedCompletion", "financialImpactDate", "statusComments", "financeApproval", "attachment", "functions", "divisions", "pmts", "productLines", "productNumbers", "peopleRoles")

    def __init__(self, repository: ActivityRepository):
        self.repository = repository

    def migrate(self, body: dict[str, Any], actor: str) -> dict[str, Any]:
        records = body.get("records")
        if not isinstance(records, list):
            raise ApiError(400, "Validation failed", "records must be an array.", {"records": ["Provide the local pmtLocal collection."]})
        imported = skipped = failed = 0
        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                failed += 1
                results.append({"index": index, "outcome": "Failed", "error": "Record must be an object."})
                continue
            activity = {**record, "id": str(record.get("id", "")).strip(), "source": "Local", "legacy": False}
            activity["lifecycle"] = activity.get("lifecycle") or "IL1"
            activity["priority"] = activity.get("priority") or ("Prioritized" if activity.get("prioritized") else "Backlog")
            activity["activityStatus"] = activity.get("activityStatus") or "Not started"
            key = activity["id"]
            if key in seen:
                failed += 1
                results.append({"index": index, "id": key, "outcome": "Failed", "error": "Duplicate ID in migration input; resolve the duplicate before retrying."})
                continue
            seen.add(key)
            existing = self.repository.get(key, include_deleted=True) if key else None
            if existing:
                if existing.get("source") == "Local" and self._same_local_activity(existing, activity):
                    skipped += 1
                    results.append({"index": index, "id": key, "outcome": "Skipped", "error": "The same local activity already exists."})
                else:
                    failed += 1
                    results.append({"index": index, "id": key, "outcome": "Failed", "error": "Conflicting activity ID exists; no record was changed."})
                continue
            errors = validate_activity(activity, creating=True)
            if errors:
                failed += 1
                results.append({"index": index, "id": key, "outcome": "Failed", "errors": errors})
                continue
            try:
                self.repository.create(activity, actor)
                imported += 1
                results.append({"index": index, "id": key, "outcome": "Imported"})
            except Exception as error:
                failed += 1
                results.append({"index": index, "id": key, "outcome": "Failed", "error": str(error)})
        result = {"migrationId": str(uuid.uuid4()), "rowCount": len(records), "importedCount": imported, "skippedCount": skipped, "failedCount": failed, "rows": results}
        self.repository.save_local_migration(result, actor)
        return result

    def get_status(self, migration_id: str) -> dict[str, Any] | None:
        return self.repository.get_local_migration(migration_id)

    @classmethod
    def _same_local_activity(cls, existing: dict[str, Any], candidate: dict[str, Any]) -> bool:
        for field in cls.COMPARED_FIELDS:
            left, right = existing.get(field), candidate.get(field)
            if field == "productNumbers" and not right:
                right = candidate.get("scope")
            if field in cls.LIST_FIELDS:
                left_values = left if isinstance(left, list) else str(left or "").split(",")
                right_values = right if isinstance(right, list) else str(right or "").split(",")
                if sorted(str(value).strip() for value in left_values if str(value).strip()) != sorted(str(value).strip() for value in right_values if str(value).strip()):
                    return False
            elif field in cls.NUMBER_FIELDS:
                try:
                    if (None if left in (None, "") else float(left)) != (None if right in (None, "") else float(right)):
                        return False
                except (TypeError, ValueError):
                    return False
            elif str(left or "").strip() != str(right or "").strip():
                return False
        return True

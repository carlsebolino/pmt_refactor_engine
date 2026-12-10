"""Immutable baseline and disposable demo-session database operations."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import sqlite3
import stat
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .import_services import LegacyExcelImportService
from .sqlite_repository import ROOT, SqliteActivityRepository

BASELINE_DIR = ROOT / "data" / "baseline"
BASELINE_PATH = BASELINE_DIR / "pmt-demo-baseline.db"
BASELINE_MANIFEST_PATH = BASELINE_DIR / "baseline-manifest.json"
SESSION_DIR = ROOT / "data" / "session"
SESSION_PATH = SESSION_DIR / "pmt-demo-session.db"
SESSION_MANIFEST_PATH = SESSION_DIR / "session-manifest.json"
SESSION_LOCK_PATH = SESSION_DIR / ".demo.lock"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _readonly_summary(path: Path) -> dict[str, Any]:
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_keys = connection.execute("PRAGMA foreign_key_check").fetchall()
        count = connection.execute("SELECT COUNT(*) FROM MaintenanceActivities WHERE IsDeleted = 0").fetchone()[0]
        local_count = connection.execute("SELECT COUNT(*) FROM MaintenanceActivities WHERE Source <> 'LegacyExcel' OR IsLegacy <> 1").fetchone()[0]
        versions = [row[0] for row in connection.execute("SELECT MigrationId FROM SchemaMigrations ORDER BY MigrationId")]
        return {"integrity": integrity, "foreignKeyErrors": len(foreign_keys), "activityCount": count, "nonLegacyCount": local_count, "schemaMigrations": versions}
    finally:
        connection.close()


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    temporary = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def build_baseline(source_path: str | Path, baseline_path: str | Path = BASELINE_PATH, force: bool = False) -> dict[str, Any]:
    source = Path(source_path).resolve()
    destination = Path(baseline_path).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Source workbook not found: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = destination.parent / "baseline-manifest.json"
    source_before = sha256_file(source)
    workbook_bytes = source.read_bytes()
    if hashlib.sha256(workbook_bytes).hexdigest() != source_before:
        raise RuntimeError("The source workbook changed while it was being read.")
    if not force and destination.exists() and manifest_path.exists():
        try:
            existing_manifest, _ = verify_baseline(destination, manifest_path)
        except (OSError, RuntimeError, sqlite3.Error, json.JSONDecodeError):
            pass
        else:
            if existing_manifest.get("sourceFileName") == source.name and existing_manifest.get("sourceSha256") == source_before:
                return existing_manifest

    temporary = destination.with_name(destination.name + f".{uuid.uuid4().hex}.tmp")
    temporary.unlink(missing_ok=True)
    try:
        repository = SqliteActivityRepository(temporary)
        result = LegacyExcelImportService(repository).import_workbook({"fileName": source.name, "contentBase64": __import__("base64").b64encode(workbook_bytes).decode("ascii")}, "Admin")
        if result["FailedCount"]:
            raise RuntimeError(f"Baseline import had {result['FailedCount']} failed rows; existing baseline was not replaced.")
        summary = _readonly_summary(temporary)
        if summary["integrity"] != "ok" or summary["foreignKeyErrors"]:
            raise RuntimeError("Temporary baseline failed SQLite integrity/foreign-key validation.")
        with repository.connect() as connection:
            total, non_legacy = connection.execute("SELECT COUNT(*), SUM(CASE WHEN Source <> 'LegacyExcel' OR IsLegacy <> 1 THEN 1 ELSE 0 END) FROM MaintenanceActivities WHERE IsDeleted=0").fetchone()
        if non_legacy:
            raise RuntimeError("Baseline contains non-legacy or mutable seed rows.")
        if int(total or 0) != result["ImportedCount"]:
            raise RuntimeError("Baseline activity count does not match the import summary.")
        if sha256_file(source) != source_before:
            raise RuntimeError("The source workbook changed during baseline creation.")
        manifest = {
            "sourceFileName": source.name,
            "sourceSha256": source_before,
            "sourceRowCount": result["RowCount"],
            "canonicalActivityCount": int(total or 0),
            "skippedDuplicateCount": result["SkippedCount"],
            "failedCount": result["FailedCount"],
            "canonicalizationPolicy": "First occurrence per legacy activity ID is operational; later rows are retained in LegacyImportRows.",
            "sqliteSchemaVersion": summary["schemaMigrations"],
            "generatedAtUtc": utc_now(),
        }
        try:
            if destination.exists():
                destination.chmod(stat.S_IREAD | stat.S_IWRITE)
            os.replace(temporary, destination)
        except OSError:
            if destination.exists():
                destination.chmod(stat.S_IREAD)
            raise
        manifest["baselineSha256"] = sha256_file(destination)
        _atomic_json(manifest_path, manifest)
        destination.chmod(stat.S_IREAD)
        return manifest
    finally:
        for path in (temporary, Path(str(temporary) + "-wal"), Path(str(temporary) + "-shm")):
            path.chmod(stat.S_IREAD | stat.S_IWRITE) if path.exists() else None
            path.unlink(missing_ok=True)


def verify_baseline(baseline_path: str | Path = BASELINE_PATH, manifest_path: str | Path = BASELINE_MANIFEST_PATH) -> tuple[dict[str, Any], dict[str, Any]]:
    baseline = Path(baseline_path).resolve()
    manifest_file = Path(manifest_path).resolve()
    if not baseline.is_file() or not manifest_file.is_file():
        raise FileNotFoundError("Demo baseline and baseline-manifest.json are required. Build the baseline first.")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if baseline.stat().st_mode & stat.S_IWRITE:
        raise RuntimeError("The immutable baseline file is writable; refusing to start Demo mode.")
    actual_hash = sha256_file(baseline)
    if actual_hash != manifest.get("baselineSha256"):
        raise RuntimeError("Baseline SHA-256 does not match its manifest; refusing to start Demo mode.")
    summary = _readonly_summary(baseline)
    if summary["integrity"] != "ok" or summary["foreignKeyErrors"]:
        raise RuntimeError("Baseline database failed integrity or foreign-key checks.")
    if summary["nonLegacyCount"]:
        raise RuntimeError("Baseline contains records not marked LegacyExcel/legacy-origin.")
    if summary["activityCount"] != manifest.get("canonicalActivityCount"):
        raise RuntimeError("Baseline activity count does not match its manifest.")
    return manifest, summary


def prepare_fresh_session(baseline_path: str | Path = BASELINE_PATH, manifest_path: str | Path = BASELINE_MANIFEST_PATH, session_path: str | Path = SESSION_PATH, session_manifest_path: str | Path = SESSION_MANIFEST_PATH) -> dict[str, Any]:
    manifest, summary = verify_baseline(baseline_path, manifest_path)
    session_file = Path(session_path).resolve()
    if Path(baseline_path).resolve() == session_file:
        raise RuntimeError("Baseline and session database paths must be different.")
    session_file.parent.mkdir(parents=True, exist_ok=True)
    for path in (session_file, Path(str(session_file) + "-wal"), Path(str(session_file) + "-shm")):
        if path.exists():
            path.chmod(stat.S_IREAD | stat.S_IWRITE)
            path.unlink()
    shutil.copyfile(baseline_path, session_file)
    copied = _readonly_summary(session_file)
    if copied["integrity"] != "ok" or copied["foreignKeyErrors"] or copied["activityCount"] != summary["activityCount"] or sha256_file(session_file) != manifest["baselineSha256"]:
        session_file.unlink(missing_ok=True)
        raise RuntimeError("Session copy failed its integrity, foreign-key, or activity-count check.")
    result = {
        "sessionId": str(uuid.uuid4()),
        "startedAtUtc": utc_now(),
        "baselineCreatedAtUtc": manifest["generatedAtUtc"],
        "baselineActivityCount": summary["activityCount"],
        "baselineSha256": manifest["baselineSha256"],
        "databaseResetOnNextDemoStart": True,
    }
    _atomic_json(Path(session_manifest_path).resolve(), result)
    return result


def resume_session(session_path: str | Path = SESSION_PATH, session_manifest_path: str | Path = SESSION_MANIFEST_PATH) -> dict[str, Any]:
    session_file = Path(session_path).resolve()
    metadata_path = Path(session_manifest_path).resolve()
    if not session_file.is_file() or not metadata_path.is_file():
        raise FileNotFoundError("No previous demo session exists to resume. Use scripts/start_demo.py first.")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    summary = _readonly_summary(session_file)
    if summary["integrity"] != "ok" or summary["foreignKeyErrors"]:
        raise RuntimeError("Existing session database failed integrity or foreign-key checks.")
    return {**metadata, "currentActivityCount": summary["activityCount"]}


@contextmanager
def demo_process_lock(lock_path: str | Path = SESSION_LOCK_PATH) -> Iterator[None]:
    lock_file = Path(lock_path).resolve()
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    stream = lock_file.open("a+b")
    try:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise RuntimeError("Another PMT demo process is already using the session database.") from error
        else:
            import fcntl
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise RuntimeError("Another PMT demo process is already using the session database.") from error
        stream.seek(0)
        stream.truncate()
        stream.write(str(os.getpid()).encode("ascii"))
        stream.flush()
        yield
    finally:
        try:
            stream.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        stream.close()


def ensure_port_available(host: str, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.25)
        if probe.connect_ex((host, port)) == 0:
            raise RuntimeError(f"A process is already listening on {host}:{port}; stop it before starting a demo session.")

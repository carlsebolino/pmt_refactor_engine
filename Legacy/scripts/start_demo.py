from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.demo_sessions import BASELINE_PATH, SESSION_PATH, demo_process_lock, ensure_port_available, prepare_fresh_session, resume_session, verify_baseline


def main(resume: bool = False) -> int:
    host = os.environ.get("API_HOST", "127.0.0.1")
    port = int(os.environ.get("API_PORT", "5000"))
    with demo_process_lock():
        ensure_port_available(host, port)
        if resume:
            session = resume_session()
            baseline, _ = verify_baseline()
            if session.get("baselineSha256") != baseline.get("baselineSha256"):
                raise RuntimeError("The current baseline differs from this session's baseline. Use start_demo.py to create a fresh session.")
        else:
            session = prepare_fresh_session()
        os.environ.update({
            "APP_MODE": "demo",
            "APP_ENVIRONMENT": "Development",
            "APP_DATA_MODE": "sqlite",
            "DEVELOPMENT_AUTH_ENABLED": "true",
            "API_HOST": host,
            "API_PORT": str(port),
            "API_BASE_URL": os.environ.get("API_BASE_URL", "/api/v1"),
            "SQLITE_DATABASE_PATH": str(SESSION_PATH),
            "DEMO_BASELINE_PATH": str(BASELINE_PATH),
            "DEMO_SESSION_MANIFEST": str(SESSION_PATH.parent / "session-manifest.json"),
            "DEMO_SESSION_ID": session["sessionId"],
            "DEMO_SESSION_STARTED_AT_UTC": session["startedAtUtc"],
            "DEMO_BASELINE_CREATED_AT_UTC": session["baselineCreatedAtUtc"],
            "DEMO_BASELINE_ACTIVITY_COUNT": str(session["baselineActivityCount"]),
            "PMT_DEMO_LOCK_PID": str(os.getpid()),
        })
        print("PMT RESUMED DEMO SESSION" if resume else "PMT DEMO SESSION")
        print(f"Baseline: {BASELINE_PATH}")
        print(f"Session database: {SESSION_PATH}")
        if resume:
            print(f"Current activity count: {session['currentActivityCount']}")
        else:
            print(f"Baseline activity count: {session['baselineActivityCount']}")
        print(f"Session ID: {session['sessionId']}")
        print(f"Application URL: http://localhost:{port}/")
        print("This command resumes without resetting session changes." if resume else "Changes are temporary and will be discarded by the next fresh demo start.")
        from backend.server import main as run_server
        run_server()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

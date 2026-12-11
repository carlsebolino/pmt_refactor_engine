from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import date

API = os.environ.get("PMT_API_URL", "http://localhost:5000/api/v1").rstrip("/")


def request(path: str, method: str = "GET", body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"X-Development-Role": "User"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req) as response:
        return json.load(response) if response.status != 204 else None


def main() -> int:
    today = date.today().isoformat()
    for index, (purpose, subpurpose, function, part) in enumerate([
        ("Quality", "Red alert", "PD", "DEMO-PN-100"),
        ("Growth", "Customer support", "S&M", "DEMO-PN-200"),
        ("Supply continuity", "Resourcing", "Purchasing", "DEMO-PN-300"),
    ], start=1):
        activity_id = f"DEMO-LOCAL-{index}"
        try:
            request("/maintenance-activities/" + activity_id)
            print(f"Skipped existing {activity_id}")
            continue
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
        activity = {
            "id": activity_id, "title": f"Local demonstration activity {index}",
            "description": "Representative local-only record for API and portfolio verification.",
            "complexity": "Simple", "lifecycle": "IL1", "priority": "Backlog", "activityStatus": "Not started",
            "purpose1": purpose, "purpose2": subpurpose, "function": function,
            "scope": part, "productNumbers": [part], "pctm": 1, "revenue": 0, "capex": 0, "opex": 0,
            "capexOwner": "IND", "initiator": "Development seed", "driver": "Development seed",
            "requestedDate": today, "plannedStart": today, "plannedCompletion": today,
            "functions": [function], "divisions": ["DBS"], "pmts": ["PMT A"], "productLines": ["Demo line"],
        }
        created = request("/maintenance-activities", "POST", activity)
        print(f"Created {created['id']} at version {created['version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

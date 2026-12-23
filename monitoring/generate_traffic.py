"""Generate a small, bounded mix of requests against the local API only."""

import argparse
import json
import time
import urllib.error
import urllib.request
from uuid import uuid4

BASE_URL = "http://127.0.0.1:8000"


def request(method: str, path: str, payload: dict | None = None) -> tuple[int, dict | list]:
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=3) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=int, default=75, help="Traffic duration in seconds")
    parser.add_argument("--interval", type=float, default=3, help="Seconds between request batches")
    args = parser.parse_args()
    if not 1 <= args.duration <= 300 or not 0.5 <= args.interval <= 30:
        parser.error("duration must be 1-300 and interval must be 0.5-30")

    deadline = time.monotonic() + args.duration
    batches = 0
    counts: dict[int, int] = {}
    while time.monotonic() < deadline:
        results = [request("GET", "/health"), request("GET", "/incidents")]
        created = request("POST", "/incidents", {
            "title": "Demo incident", "description": "Local monitoring traffic", "severity": "low"
        })
        results.append(created)
        if created[0] == 201:
            results.append(request("PATCH", f"/incidents/{created[1]['id']}", {"status": "resolved"}))
        results.append(request("GET", f"/incidents/{uuid4()}"))
        results.append(request("POST", "/incidents", {
            "title": "", "description": "Invalid local demo request", "severity": "low"
        }))
        for code, _ in results:
            counts[code] = counts.get(code, 0) + 1
        batches += 1
        time.sleep(min(args.interval, max(0, deadline - time.monotonic())))
    print(f"Completed {batches} local batches: {dict(sorted(counts.items()))}")


if __name__ == "__main__":
    main()

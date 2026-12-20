"""Has today's shadow run happened by the time the support day starts? If not, one issue and a restart.

    python -m shadow.heartbeat --file ledger/runs.jsonl --client example
    python -m shadow.heartbeat ... --drill     # any day, any time: test the alarm end to end, marked as a drill
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path

from .client import Client, load
from .ledger import read, ts


def _day(row: dict, client: Client) -> date:
    """The day a run processed. A rerun of an old day today does not cover today (second drill, 20 Dec 2026)."""
    if row.get("day"):
        return date.fromisoformat(row["day"])
    return ts(row["started"]).astimezone(client.tz).date()


def check(rows: list[dict], client: Client, now: datetime, drill: bool = False) -> dict:
    local = now.astimezone(client.tz)
    if local.weekday() >= 5 and not drill:
        return {"state": "weekend"}
    today = local.date()
    if any(r["status"] in ("success", "empty", "stop") and _day(r, client) == today for r in rows):
        return {"state": "ok"}
    hh, mm = (int(x) for x in client.day_starts.split(":"))
    if (local.hour, local.minute) < (hh, mm) and not drill:
        return {"state": "not_due", "deadline": client.day_starts}
    return {"state": "missing", "deadline": client.day_starts, "date": today.isoformat(), "drill": drill}


def restart_inputs(res: dict, client_file: str) -> dict:
    """Inputs for the shadow run the heartbeat starts: the client and the missing day, always explicit.

    An empty day is not "today" on GitHub: a workflow_dispatch input left empty takes its default, which is the sample
    day. The first drill (20 Dec 2026) restarted the 18 Dec sample instead of the missing day, so the day is passed.
    """
    return {"client": client_file, "day": res["date"]}


def _gh(method: str, url: str, body: dict | None = None):   # pragma: no cover - network
    req = urllib.request.Request(f"https://api.github.com{url}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def raise_alarm(res: dict, client: Client, client_file: str, repo: str) -> None:   # pragma: no cover - network
    label = "heartbeat-drill" if res["drill"] else "heartbeat"
    title = ("Drill: " if res["drill"] else "") + f"shadow run had not run by {res['deadline']} on {res['date']}"
    body = (f"The daily shadow run for {client.name} had not happened by {res['deadline']} {client.timezone}. "
            f"The heartbeat has started it.{' This is a drill: close it once the run shows in the ledger.' if res['drill'] else ''}"
            f"\n\nFor: {client.reviewer_role}")
    found = [i for i in _gh("GET", f"/repos/{repo}/issues?state=open&labels={label}&per_page=50") or [] if "pull_request" not in i]
    if found:
        _gh("POST", f"/repos/{repo}/issues/{found[0]['number']}/comments", {"body": title})
    else:
        _gh("POST", f"/repos/{repo}/issues", {"title": title, "body": body, "labels": [label]})
    _gh("POST", f"/repos/{repo}/actions/workflows/shadow-run.yml/dispatches",
        {"ref": "main", "inputs": restart_inputs(res, client_file)})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m shadow.heartbeat")
    ap.add_argument("--file", type=Path, required=True)
    ap.add_argument("--client", required=True)
    ap.add_argument("--drill", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    client = load(a.client)
    res = check(read(a.file), client, datetime.now(UTC), a.drill)
    print(json.dumps(res))
    if res["state"] == "missing" and not a.dry_run and os.environ.get("GITHUB_REPOSITORY"):
        raise_alarm(res, client, a.client, os.environ["GITHUB_REPOSITORY"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

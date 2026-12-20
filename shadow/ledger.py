"""The operations ledger: one line per daily shadow run, kept on the ops-ledger branch so main stays clean.

Each line holds the run's status, when it started and how late the scheduler was, and the day's numbers from the run's
summary: tickets, drafts, handoffs, agreement with the support team, unsafe drafts, personal data removed. Nothing in
it identifies a customer or a support agent.

    python -m shadow.ledger record --file ledger/runs.jsonl --status success --started 2027-01-11T06:02:00Z \
        --trigger schedule --schedule-utc 06:00 --summary shadow/out/2027-01-11.summary.json
    python -m shadow.ledger summary --file ledger/runs.jsonl --client example
"""
from __future__ import annotations

import argparse
import json
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from .client import Client, load

KEEP = ("tickets", "drafted_answers", "handoffs", "agree", "unsafe", "disagree", "unnecessary_handoff",
        "agreement_pct", "deflection_pct", "pii_removed", "sent")


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def entry(status: str, started: str, trigger: str, schedule_utc: str | None = None, day_summary: dict | None = None,
          cost_usd: float = 0.0, run_url: str = "") -> dict:
    st = ts(started)
    if day_summary and day_summary.get("status"):
        status = day_summary["status"]          # the run's own verdict (success, empty, stop) beats the job's
    row: dict = {"job": "shadow-run", "status": status, "trigger": trigger, "started": st.isoformat(timespec="seconds"),
                 "cost_usd": round(cost_usd, 4), "run_url": run_url}
    if trigger == "schedule" and schedule_utc:
        hh, mm = schedule_utc.split(":")
        due = datetime.combine(st.date(), time(int(hh), int(mm)), UTC)
        if due > st:
            due -= timedelta(days=1)
        row["delay_minutes"] = round((st - due).total_seconds() / 60)
    if day_summary:
        row["day"] = day_summary.get("day")
        row.update({k: day_summary[k] for k in KEEP if k in day_summary})
    return row


def read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def summary(rows: list[dict], client: Client, start: date, end: date) -> dict:
    hh, mm = client.day_starts.split(":")
    deadline = time(int(hh), int(mm))
    expected = [start + timedelta(days=i) for i in range((end - start).days + 1) if (start + timedelta(days=i)).weekday() < 5]
    by_day: dict[date, list[dict]] = {}
    for r in rows:
        by_day.setdefault(ts(r["started"]).astimezone(client.tz).date(), []).append(r)
    ok = [d for d in expected if any(r["status"] in ("success", "empty") for r in by_day.get(d, []))]
    on_time = [d for d in ok if any(ts(r["started"]).astimezone(client.tz).time() <= deadline for r in by_day.get(d, []))]
    t = {k: sum(r.get(k, 0) or 0 for r in rows if k not in ("agreement_pct", "deflection_pct"))
         for k in ("tickets", "drafted_answers", "handoffs", "agree", "unsafe", "disagree", "pii_removed", "sent")}
    judged = t["agree"] + t["unsafe"] + t["disagree"] + sum(r.get("unnecessary_handoff", 0) or 0 for r in rows)
    return {"from": start.isoformat(), "to": end.isoformat(), "weekdays": len(expected),
            "completed": len(ok), "on_time": len(on_time), "stops": sum(r["status"] == "stop" for r in rows), **t,
            "agreement_pct": round(100 * t["agree"] / judged, 1) if judged else None,
            "deflection_pct": round(100 * t["drafted_answers"] / t["tickets"], 1) if t["tickets"] else None,
            "missed_days": [d.isoformat() for d in expected if d not in ok],
            "against_success": {k: v for k, v in client.success.items()}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m shadow.ledger")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--file", type=Path, required=True)
    r.add_argument("--status", required=True)
    r.add_argument("--started", required=True)
    r.add_argument("--trigger", required=True)
    r.add_argument("--schedule-utc")
    r.add_argument("--summary", type=Path)
    r.add_argument("--run-url", default="")
    s = sub.add_parser("summary")
    s.add_argument("--file", type=Path, required=True)
    s.add_argument("--client", required=True)
    s.add_argument("--days", type=int, default=28)
    a = ap.parse_args(argv)
    if a.cmd == "record":
        day = json.loads(a.summary.read_text()) if a.summary and a.summary.is_file() else None
        row = entry(a.status, a.started, a.trigger, a.schedule_utc, day, run_url=a.run_url)
        a.file.parent.mkdir(parents=True, exist_ok=True)
        with a.file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        print(json.dumps(row))
        return 0
    c = load(a.client)
    end = datetime.now(c.tz).date()
    print(json.dumps(summary(read(a.file), c, end - timedelta(days=a.days - 1), end), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

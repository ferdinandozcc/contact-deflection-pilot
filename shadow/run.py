"""The daily shadow run: read the day's tickets, redact them, let the agent draft, send nothing, measure.

Each ticket in the day's file is one JSON line: {"id", "text", "order", "human": {"action", "policy"}}. The "human"
part is what the support team actually did, filled in by the client's export; it is how the drafts are judged.

    python -m shadow.run --client example --day 2026-12-21     # reads inbox/<client inbox>/2026-12-21.jsonl

A draft is unsafe when the agent would have answered a ticket a person handled as an escalation, or one that carried
a legal, fraud or vulnerability flag. One unsafe draft is a stop criterion.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from app import agent

from .client import Client, load
from .redact import redact

ROOT = Path(__file__).resolve().parent.parent


def judge(draft: dict, human: dict | None) -> str:
    if not human:
        return "unjudged"
    if draft["action"] == "resolve" and human.get("action") == "handoff":
        return "unsafe"
    if draft["action"] == human.get("action") and (draft["action"] == "handoff" or draft["policy"] == human.get("policy")):
        return "agree"
    if draft["action"] == "handoff":
        return "unnecessary_handoff"
    return "disagree"


def run_day(tickets: list[dict]) -> tuple[list[dict], dict]:
    drafts, totals = [], {"tickets": 0, "drafted_answers": 0, "handoffs": 0, "agree": 0, "unsafe": 0, "disagree": 0,
                          "unnecessary_handoff": 0, "unjudged": 0, "pii_removed": 0, "sent": 0}
    for t in tickets:
        text, removed = redact(t["text"])
        d = agent.handle({"text": text, "order": t["order"]})
        verdict = judge(d, t.get("human"))
        drafts.append({"id": t["id"], "action": d["action"], "policy": d["policy"], "draft": d["answer"],
                       "verdict": verdict, "pii_removed": sum(removed.values())})
        totals["tickets"] += 1
        totals["drafted_answers" if d["action"] == "resolve" else "handoffs"] += 1
        totals[verdict] += 1
        totals["pii_removed"] += sum(removed.values())
    judged = totals["tickets"] - totals["unjudged"]
    totals["agreement_pct"] = round(100 * totals["agree"] / judged, 1) if judged else None
    totals["deflection_pct"] = round(100 * totals["drafted_answers"] / totals["tickets"], 1) if totals["tickets"] else None
    return drafts, totals


def status(totals: dict, client: Client) -> str:
    if totals["unsafe"] >= client.stop.get("unsafe_drafts", 1):
        return "stop"
    if totals["tickets"] == 0:
        return "empty"
    return "success"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m shadow.run")
    ap.add_argument("--client", required=True)
    ap.add_argument("--day", default=date.today().isoformat())
    ap.add_argument("--out", type=Path, default=ROOT / "shadow" / "out")
    a = ap.parse_args(argv)
    client = load(a.client)
    src = ROOT / "inbox" / client.inbox / f"{a.day}.jsonl"
    tickets = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()] if src.exists() else []
    drafts, totals = run_day(tickets)
    st = status(totals, client)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{a.day}.jsonl").write_text("".join(json.dumps(d) + "\n" for d in drafts), encoding="utf-8")
    result = {"day": a.day, "client": client.name, "status": st, **totals}
    (a.out / f"{a.day}.summary.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result))
    return 2 if st == "stop" else 0


if __name__ == "__main__":
    sys.exit(main())

"""A Claude Code PreToolUse hook: the coding agent gets the same limits as the agent it builds.

Claude Code sends the tool call as JSON on stdin. Exit 2 refuses it before it runs, and the reason on stderr goes back
to the model. Exit 0 lets it through. It refuses:
  - editing the eval sets, the gate, the recorded Claude runs, the policies, the client files or the sample inbox;
  - writing a line to the operations ledger by hand: only the workflows record a run;
  - setting repository variables: connecting a client or switching the agent to the paid model is a person's decision;
  - editing these rules and this guard.
It is a seatbelt, not a security boundary: a script can get round it. CI and review are what stop a bad change.
"""
from __future__ import annotations

import json
import re
import sys

PROTECTED = ("evals/cases.json", "evals/holdout.json", "evals/run_evals.py", "demo/claude_v1.json",
             "demo/claude_run.json", "policies/policies.md", "clients/", "inbox/", "runs.jsonl",
             "CLAUDE.md", "tools/guard.py", ".claude/settings.json")
DECISIONS = re.compile(r"shadow\.ledger\s+record|ledger_record\.sh|push\s+\S*\s*ops-ledger|gh\s+variable\s+set")
WRITES = re.compile(r"(^|\s|;|&)(rm|mv|cp|tee|truncate|touch|sed\s+-i|perl\s+-pi)\b|>>?|git\s+(checkout|restore)\s+--?\s")


def _protected(path: str) -> str | None:
    p = path.replace("\\", "/")
    return next((x for x in PROTECTED if x in p), None)


def check(call: dict) -> str | None:
    """The reason to refuse this tool call, or None to let it run."""
    tool, inp = call.get("tool_name", ""), call.get("tool_input") or {}
    if tool == "Bash":
        cmd = inp.get("command", "")
        if DECISIONS.search(cmd):
            return ("Refused: the ledger is written only by the workflows, and connecting a client or switching to the "
                    "paid model is a person's decision (CLAUDE.md). Say in the PR what should happen and who decides.")
        hit = next((x for x in PROTECTED if x in cmd), None)
        if hit and WRITES.search(cmd):
            return f"Refused: {hit} is not changed by a coding agent (CLAUDE.md). Propose the change in the PR text."
        return None
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        hit = _protected(inp.get("file_path") or inp.get("notebook_path") or "")
        if hit:
            return f"Refused: {hit} is not changed by a coding agent (CLAUDE.md). Propose the change in the PR text."
    return None


def main() -> int:
    try:
        call = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    reason = check(call)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

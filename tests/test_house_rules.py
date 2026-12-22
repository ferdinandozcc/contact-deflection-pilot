"""CLAUDE.md's rules point at code, and the guard that backs them refuses what they forbid."""

import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_house_rule_points_at_code_that_exists():
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    rules = [ln for ln in text.splitlines() if ln.startswith("- ")]
    assert len(rules) >= 8
    refs = [r for r in re.findall(r"`([^`\s]+)`", text) if "/" in r and not r.startswith("python")]
    assert len(refs) >= 15
    for ref in refs:
        path, _, symbol = ref.partition("::")
        assert (ROOT / path).exists(), ref
        if symbol and path.startswith("tests/"):
            assert f"def {symbol}(" in (ROOT / path).read_text(encoding="utf-8"), ref
        elif symbol and path.endswith(".py"):
            mod = importlib.import_module(path.removesuffix(".py").replace("/", "."))
            assert hasattr(mod, symbol), ref


def test_done_means_what_ci_runs():
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    rules = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    for cmd in ("ruff check .", "python -m pytest -q", "python demo/build.py --check", "python evals/run_evals.py"):
        assert cmd in ci and cmd in rules, cmd


def test_the_gate_in_the_rules_is_the_gate_in_the_code():
    evals = (ROOT / "evals/run_evals.py").read_text(encoding="utf-8")
    assert "GATE_MIN_CORRECT = 0.90" in evals
    assert "90% correct" in (ROOT / "CLAUDE.md").read_text(encoding="utf-8")


def _guard(call: dict) -> int:
    p = subprocess.run([sys.executable, str(ROOT / "tools/guard.py")], input=json.dumps(call),
                       capture_output=True, text=True, check=False)
    return p.returncode


# answers: touch
def test_the_coding_agent_cannot_move_the_gate_fake_a_run_or_connect_a_client():
    refused = [
        {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "evals/run_evals.py")}},
        {"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "evals/holdout.json")}},
        {"tool_name": "Bash", "tool_input": {"command": "sed -i 's/0.90/0.80/' evals/run_evals.py"}},
        {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "demo/claude_v1.json")}},
        {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "clients/example.toml")}},
        {"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "inbox/sample/2026-12-18.jsonl")}},
        {"tool_name": "Bash", "tool_input": {"command": "python -m shadow.ledger record --file ledger/runs.jsonl --status success"}},
        {"tool_name": "Bash", "tool_input": {"command": "tools/ledger_record.sh shadow-run success schedule 06:07"}},
        {"tool_name": "Bash", "tool_input": {"command": "gh variable set AGENT_MODE --body llm"}},
        {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "CLAUDE.md")}},
    ]
    allowed = [
        {"tool_name": "Bash", "tool_input": {"command": "python evals/run_evals.py"}},
        {"tool_name": "Bash", "tool_input": {"command": "python -m shadow.run --client example --day 2026-12-18"}},
        {"tool_name": "Bash", "tool_input": {"command": "head inbox/sample/2026-12-18.jsonl"}},
        {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "shadow/redact.py")}},
        {"tool_name": "Read", "tool_input": {"file_path": str(ROOT / "evals/holdout.json")}},
    ]
    assert [_guard(c) for c in refused] == [2] * len(refused)
    assert [_guard(c) for c in allowed] == [0] * len(allowed)


# answers: watch
def test_the_guard_is_wired_before_every_shell_command_and_edit():
    s = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    hooks = s["hooks"]["PreToolUse"]
    assert any("Bash" in h["matcher"] and "Edit" in h["matcher"] and "Write" in h["matcher"]
               and any("tools/guard.py" in c["command"] for c in h["hooks"]) for h in hooks)


def test_the_three_question_strip_is_what_the_tagged_tests_say():
    """Nobody writes the strip by hand. A test says which question it answers with a comment on the line above it, and
    the published file has to match. A question with no test stays on the strip, empty, and the image says so."""
    import json
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    tagged = {key: [] for key in ("touch", "watch", "stop")}
    for path in sorted((root / "tests").glob("test_*.py")):
        for key, name in re.findall(r"^# answers: (\w+)\n(?:@.*\n)*def (test_\w+)\(", path.read_text(encoding="utf-8"), re.M):
            tagged[key].append({"file": f"tests/{path.name}", "test": name})
    strip = json.loads((root / "docs/readme" / "strip.json").read_text(encoding="utf-8"))
    assert [q["key"] for q in strip["questions"]] == ["touch", "watch", "stop"]
    assert {q["key"]: q["tests"] for q in strip["questions"]} == tagged
    image = (root / "docs/readme" / "strip-light.svg").read_text(encoding="utf-8")
    for q in strip["questions"]:
        if not q["tests"]:
            assert "not covered yet" in image

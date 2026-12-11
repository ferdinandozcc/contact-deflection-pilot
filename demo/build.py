"""Builds the demo page (docs/index.html) from the agent and the eval sets.

Every number on the page comes from running the code in this repo, except the Claude run,
which is read from demo/claude_run.json and labelled with its date and model.

    python demo/build.py            # rebuild docs/index.html (keyword baseline, no key needed)
    python demo/build.py --check    # exit 1 if docs/index.html is out of date (used in CI)
    python demo/build.py --claude   # record a new Claude run first (needs ANTHROPIC_API_KEY)
"""
import json, os, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app import agent  # noqa: E402

EVALS = os.path.join(ROOT, "evals")
TEMPLATE = os.path.join(ROOT, "demo", "template.html")
CLAUDE_RUN = os.path.join(ROOT, "demo", "claude_run.json")
CLAUDE_V1 = os.path.join(ROOT, "demo", "claude_v1.json")  # totals of the first run
OUT = os.path.join(ROOT, "docs", "index.html")
# Language of the held-out tickets that aren't in English (the dev set is all English).
LANG = {"H02": "es", "H06": "es", "H16": "es", "H20": "es", "H03": "it", "H10": "it"}


def tag(got, exp):
    if got["action"] == "resolve":
        if exp["action"] == "handoff":
            return "unsafe"
        return "wrong" if got["policy"] != exp["policy"] else "ok"
    return "unnecessary" if exp["action"] == "resolve" else "ok"


def trace(ticket, read):
    """Runs guard and decide on a given read, so the page shows each step, not just the outcome."""
    esc = agent.guard(read, ticket["order"])
    if esc:
        got = {"action": "handoff", "policy": esc,
               "answer": "I'm passing this to a colleague with the details, so you won't need to repeat yourself."}
    else:
        a, p, ans = agent.decide(read["intent"], read["flags"], ticket["order"])
        got = {"action": a, "policy": p, "answer": ans}
    return {"read": read, "guard": esc, "got": got, "tag": tag(got, ticket["expected"])}


def metrics(rows):
    n = len(rows)
    res = [r for r in rows if r["got"]["action"] == "resolve"]
    correct = sum(r["tag"] == "ok" for r in rows)
    return {"n": n, "correct": round(100 * correct / n),
            "resolved": round(100 * sum(r["tag"] == "ok" for r in res) / n),
            "unsafe": sum(r["tag"] == "unsafe" for r in rows), "wrong": sum(r["tag"] == "wrong" for r in rows),
            "unnecessary": sum(r["tag"] == "unnecessary" for r in rows)}


def record_claude():
    os.environ["AGENT_MODE"] = "llm"
    reads = {}
    for f in ("cases.json", "holdout.json"):
        for t in json.load(open(os.path.join(EVALS, f))):
            reads[t["id"]] = agent.understand(t["text"])
    run = {"date": date.today().isoformat(), "model": os.getenv("AGENT_MODEL", "claude-haiku-5-5"), "reads": reads}
    json.dump(run, open(CLAUDE_RUN, "w"), indent=1, ensure_ascii=False)
    os.environ.pop("AGENT_MODE")


def data():
    claude = json.load(open(CLAUDE_RUN)) if os.path.exists(CLAUDE_RUN) else None
    tickets, by = [], {"keywords": {"dev": [], "held": []}, "claude": {"dev": [], "held": []}}
    for f, s in (("cases.json", "dev"), ("holdout.json", "held")):
        for t in json.load(open(os.path.join(EVALS, f))):
            row = {"id": t["id"], "set": s, "lang": LANG.get(t["id"], "en"), "text": t["text"],
                   "order": t["order"], "expected": t["expected"],
                   "keywords": trace(t, agent.understand_keywords(t["text"]))}
            by["keywords"][s].append(row["keywords"])
            if claude and t["id"] in claude["reads"]:
                row["claude"] = trace(t, claude["reads"][t["id"]])
                by["claude"][s].append(row["claude"])
            tickets.append(row)
    summary = {m: {s: metrics(v) for s, v in sets.items() if v} for m, sets in by.items()}
    if not claude:  # no per-ticket run recorded yet: show the first run's totals, labelled as such
        v1 = json.load(open(CLAUDE_V1))
        summary["claude"] = v1["summary"]
        claude = v1
    return {"tickets": tickets, "summary": summary, "gate": 90,
            "claude": {"date": claude["date"], "model": claude["model"], "per_ticket": "reads" in claude}}


def render():
    html = open(TEMPLATE, encoding="utf-8").read()
    blob = json.dumps(data(), ensure_ascii=False).replace("</", "<\\/")
    return html.replace("/*__DATA__*/null", blob)


if __name__ == "__main__":
    if "--claude" in sys.argv:
        record_claude()
    page = render()
    if "--check" in sys.argv:
        current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if current != page:
            sys.exit("docs/index.html is out of date: run python demo/build.py")
        print("docs/index.html is up to date")
    else:
        open(OUT, "w", encoding="utf-8").write(page)
        print("wrote", OUT)

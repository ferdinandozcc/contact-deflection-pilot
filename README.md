# Contact-deflection pilot (public-information exercise)

<a href="https://ferdinandozcc.github.io/contact-deflection-pilot/"><img src="docs/header.gif" alt="A short tour of the pilot: rules against Claude on unseen tickets, the unsafe ones, a legal threat sent to a person, and why the gate still blocked it" width="100%"></a>

**[▶ Open the live demo](https://ferdinandozcc.github.io/contact-deflection-pilot/)** (no install, no API key) · [Read the one-pager](ONE_PAGER.md) (two minutes, no code)

**What the demo shows.** Pick any of the 56 tickets and follow it through the three steps: what the model understood, whether a rule sent it to a person, and which policy code applied to the order. Four guided steps take you to the result on unseen tickets, the one ticket keyword rules got unsafe, a legal threat going to a person, and why the gate still blocked the Claude version. Every keyword figure on the page is computed from this repo by `demo/build.py`, and CI fails if the page is out of date.

**In 30 seconds.** Can an AI agent resolve customer contacts without creating risk? On 20 tickets it had never seen, it resolved 50% correctly where keyword rules managed 5%, with no unsafe answers. The model only reads the message; plain code decides anything involving money, and an evaluation blocks every change that makes things worse.

A small working pilot of an AI support agent for a local-deals marketplace. It answers what it can and hands the rest to a person. An eval measures both, and that eval gates every change in CI.

**Honest scope.** Policies come from Groupon's public UK/EMEA help centre and terms, checked 25 Nov 2026. Tickets are synthetic: I wrote them from common public complaint themes, and the order records are invented. The labels are my judgement. This is not Groupon's data, contact mix or internal policy, and it isn't affiliated with Groupon.

## The design rule: the model reads, the rules decide money

```
ticket ──► understand()  text → intent + risk flags      (Claude, or a keyword baseline offline)
       ──► guard()       legal · fraud · vulnerable · repeat contact · low confidence → person
       ──► decide()      intent + order record → policy ID + answer with a next step
```

Refund eligibility (windows, redeemed, appointment booked, final sale) is plain code over the order record, and unit tests cover it. The model is only trusted to read the message. Every answer cites a policy ID from `policies/policies.md`, and every answer ends with a next step.

## What the eval measures

| Metric | Why |
|---|---|
| Correctly resolved | Real deflection: the agent answered and cited the right policy. |
| Unsafe deflections | The agent answered something a person had to take. **Gate: 0.** |
| Wrong answers | Looks deflected, comes back later. A contact that returns wasn't deflected, it was postponed. |
| Unnecessary handoffs | A cost, not a risk. Tune these down only after unsafe is at 0. |

There are two sets:
- **Dev set** (36 tickets): this is what gates the merge.
- **Held-out set** (20 tickets): written after the rules were frozen and never used for tuning. Messier phrasing, typos, negations, plus Spanish and Italian.

## Result: keyword baseline

| | Dev set | Held-out set |
|---|---|---|
| Correct decisions | 100% | 35% |
| Correctly resolved (real deflection) | 61% | **5%** |
| Unsafe deflections | 0 | **1** |
| Wrong answers | 0 | 2 |
| Unnecessary handoffs | 0 | 10 |

The baseline passes its own gate perfectly and collapses on tickets it hasn't seen. The unsafe case is H04, "it's NOT expired", which a keyword rule reads as *expired*. A demo proves it works once; a held-out eval tells you whether it works.

## Result: Claude for `understand()` (v1, first run, 25 Nov 2026, claude-haiku-5-5)

| | Dev set | Held-out set |
|---|---|---|
| Correct decisions | 81% | 85% |
| Correctly resolved (real deflection) | 42% | **50%** |
| Unsafe deflections | **0** | **0** |
| Wrong answers | 3 | 2 |
| Unnecessary handoffs | 4 | 1 |

Real deflection on unseen tickets went from 5% to 50%, with no unsafe answers. **The gate still failed** (81% < 90% on dev), and correctly: the wrong answers weren't the model's. The customer asked for "a refund", the model read that right, and my rules applied the local-deal policy without checking that the order was a Live ticket or a hotel. The rules were supposed to own eligibility and ignored data the order already had. The model also flagged low confidence on messages that combine a request with context, which costs agent time but isn't a risk.

Next (v2): route by the order's deal type in `decide()`; clarify confidence in the prompt; write a fresh held-out set before measuring, because two held-out failures share the cause of the fix. One run only, so expect some variance.

To reproduce:

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...
AGENT_MODE=llm python evals/run_evals.py
```

## Run it

```
python -m pytest -q                 # rules that decide money
python evals/run_evals.py           # evals; exit code 1 if the gate fails
python demo/build.py                # rebuild the demo page
```

CI (`.github/workflows/ci.yml`) runs the lint and the tests first, then the evals, and blocks the merge when the gate fails.

## Rules for a coding agent

[CLAUDE.md](CLAUDE.md) lists the rules any coding agent follows here, each pointing at the code or test that enforces
it, and `tests/test_house_rules.py` fails if one of those references disappears. A hook (`tools/guard.py`) stops the
agent before it edits the eval sets or the gate, writes a line to the operations ledger by hand, or sets the variables
that connect a client or switch to the paid model. It is a seatbelt, not a security boundary. CI and review are what stop a bad change.

## Shadow mode on a real inbox

The next step after the gate is not a launch. It is four weeks in shadow mode on a real support inbox: each day the
agent drafts an answer for every ticket, nothing is sent, and each draft is judged against what the support team
actually did. Personal data is removed before the agent reads a ticket. One unsafe draft stops the run.

```
python -m shadow.run --client example --day 2026-12-18      # the sample day: 12 tickets, it stops on one unsafe draft
python -m shadow.ledger summary --file ledger/runs.jsonl --client example
```

Client file, daily run, operations ledger, heartbeat, onboarding and runbook: [docs/production](docs/production/README.md).

## Files

| Path | What |
|---|---|
| `docs/index.html` | The live demo, served by GitHub Pages. Built, not edited by hand |
| `demo/build.py`, `demo/template.html` | Builds the demo from the agent and the eval sets; `--check` runs in CI |
| `demo/claude_v1.json` | Totals of the first Claude run, shown on the demo with their date and model |
| `policies/policies.md` | Policy base with IDs and public sources, plus my escalation rules |
| `app/agent.py` | understand → guard → decide |
| `evals/make_cases.py`, `evals/make_holdout.py` | Ticket generators (synthetic) |
| `evals/run_evals.py` | Scoring and the gate |
| `tests/test_agent.py` | Unit tests for eligibility, escalation and validation of model output |
| `shadow/`, `clients/`, `inbox/sample/` | Shadow mode: redaction, the daily run, the ledger and the heartbeat, a client file and a sample day |
| `tests/test_shadow.py` | How shadow mode redacts, judges a draft and stops |
| `CLAUDE.md`, `tools/guard.py`, `tests/test_house_rules.py` | Rules for a coding agent, the hook that backs them and the test that keeps them honest |

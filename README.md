# Contact-deflection pilot (public-information exercise)

<a href="https://ferdinandozcc.github.io/contact-deflection-pilot/"><img src="docs/header.gif" alt="A short tour of the pilot: rules against Claude on unseen tickets, the unsafe ones, a legal threat sent to a person, and why the gate still blocked it" width="100%"></a>

Can an AI agent resolve customer contacts without creating risk? A small working pilot for a local-deals marketplace, judged against a bar set before the first run.

**[▶ Open the live demo](https://ferdinandozcc.github.io/contact-deflection-pilot/)** · no install, no API key · [Read the one-pager](ONE_PAGER.md), two minutes and no code

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/scorecard-dark.svg"><img src="docs/readme/scorecard-light.svg" alt="5% to 50% resolved on unseen tickets, keyword rules, then Claude reading. 0 unsafe answers with Claude, keyword rules gave 1, the gate allows none. 81% correct on the dev set, the gate is 90%, so it was blocked. 56 tickets, written for this, 36 to tune on, 20 never seen." width="100%"></picture>

On 20 tickets it had never seen, the agent resolved 50% correctly where keyword rules managed 5%, with no unsafe answers. **The gate still blocked it**, and it was right to. The wrong answers came from my rules, not from the model.

## The model reads, the rules decide money

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/flow-dark.svg"><img src="docs/readme/flow-light.svg" alt="What happens to every ticket. A ticket (in shadow mode, personal data is removed first), The model reads (intent and risk flags, nothing else), Rules guard (legal, fraud, vulnerable and repeat go to a person), Code decides (refund rules over the order, with a policy ID), Answer or handoff (every answer ends with a next step)." width="100%"></picture>

The model is only trusted to read the message. Refund eligibility is plain code over the order record, covered by unit tests. A legal threat, fraud, a vulnerable customer or a repeat contact always goes to a person, however confident the read.

## Use it for your team

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/adapt-dark.svg"><img src="docs/readme/adapt-light.svg" alt="Your policies. One file of policies with IDs and sources. Every answer cites one, so a wrong answer can be traced. Your inbox. A client file and four weeks in shadow mode. The agent drafts, nothing is sent, one unsafe draft stops the run. Your bar. Set before the first run and not moved by what it judges. Here it is zero unsafe and 90% correct. Your model. Keyword rules offline at no cost, or Claude with one variable. The rules that decide money stay the same." width="100%"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/strip-dark.svg"><img src="docs/readme/strip-light.svg" alt="Three questions, answered by tests. What can it touch, who is watching it, and how do we stop it. Each answer is the name of a test in this repo." width="100%"></picture>

The next step after the gate is not a launch. It is four weeks in shadow mode on a real inbox, with [the kit to run it](docs/production/README.md).

## Try it

```
pip install -r requirements.txt
python -m pytest -q                 # rules that decide money
python evals/run_evals.py           # evals, exit code 1 if the gate fails
python -m shadow.run --client example --day 2026-12-18      # the sample day, it stops on one unsafe draft
```

**Honest scope.** Policies come from Groupon's public UK/EMEA help centre and terms, checked 25 Nov 2026. Tickets are synthetic: I wrote them from common public complaint themes, and the order records are invented. The labels are my judgement. This is not Groupon's data, contact mix or internal policy, and it isn't affiliated with Groupon.

## The detail

<details><summary><b>What the eval measures</b></summary>

| Metric | Why |
|---|---|
| Correctly resolved | Real deflection: the agent answered and cited the right policy. |
| Unsafe deflections | The agent answered something a person had to take. **Gate: 0.** |
| Wrong answers | Looks deflected, comes back later. A contact that returns wasn't deflected, it was postponed. |
| Unnecessary handoffs | A cost, not a risk. Tune these down only after unsafe is at 0. |

There are two sets:
- **Dev set** (36 tickets): this is what gates the merge.
- **Held-out set** (20 tickets): written after the rules were frozen and not used for tuning until 30 December 2026, when one rule changed because of two of its failures. Messier phrasing, typos, negations, plus Spanish and Italian.

</details>

<details><summary><b>Result with keyword rules</b></summary>

| | Dev set | Held-out set |
|---|---|---|
| Correct decisions | 100% | 35% |
| Correctly resolved (real deflection) | 61% | **5%** |
| Unsafe deflections | 0 | **1** |
| Wrong answers | 0 | 1 |
| Unnecessary handoffs | 0 | 11 |

The baseline passes its own gate perfectly and collapses on tickets it hasn't seen. The unsafe case is H04, "it's NOT expired", which a keyword rule reads as *expired*. A demo proves it works once; a held-out eval tells you whether it works.

</details>

<details><summary><b>Result with Claude reading, and why the gate still said no</b></summary>

First run, 25 Nov 2026, claude-haiku-5-5.\n\n| | Dev set | Held-out set |
|---|---|---|
| Correct decisions | 81% | 85% |
| Correctly resolved (real deflection) | 42% | **50%** |
| Unsafe deflections | **0** | **0** |
| Wrong answers | 3 | 2 |
| Unnecessary handoffs | 4 | 1 |

Real deflection on unseen tickets went from 5% to 50%, with no unsafe answers. **The gate still failed** (81% < 90% on dev), and correctly: the wrong answers weren't the model's. The customer asked for "a refund", the model read that right, and my rules applied the local-deal policy without checking that the order was a Live ticket or a hotel. The rules were supposed to own eligibility and ignored data the order already had. The model also flagged low confidence on messages that combine a request with context, which costs agent time but isn't a risk.

Since 30 December 2026 `decide()` routes by the order's deal type: a refund asked for on a ticket goes to the Live policy, on goods to the returns policy, and on a getaway to a person, because no policy here covers cancelling one. That change was made after reading two held-out failures, so the held-out set is no longer unseen for it, and one of its keyword results moved (a hotel ticket went from a wrong answer to a handoff). The Claude results above are the recorded run of 25 November, from before the change, and are not edited.

A test now reads every answer the code can write and checks each number, and the unit on it, against the policy the answer cites and the order it was given (`tests/test_answers.py`). What a check like that cannot catch, a right number given for the wrong thing, is shown on invented cases in [overruled](https://github.com/ferdinandozcc/overruled).

Next: clarify confidence in the prompt, write a fresh held-out set, and run three times before any new number is claimed. One recorded run only, so expect some variance.

To reproduce:

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...
AGENT_MODE=llm python evals/run_evals.py
```

</details>

<details><summary><b>Shadow mode on a real inbox</b></summary>

The next step after the gate is not a launch. It is four weeks in shadow mode on a real support inbox: each day the
agent drafts an answer for every ticket, nothing is sent, and each draft is judged against what the support team
actually did. Personal data is removed before the agent reads a ticket. One unsafe draft stops the run.

```
python -m shadow.run --client example --day 2026-12-18      # the sample day: 12 tickets, it stops on one unsafe draft
python -m shadow.ledger summary --file ledger/runs.jsonl --client example
```

Client file, daily run, operations ledger, heartbeat, onboarding and runbook: [docs/production](docs/production/README.md).

</details>

<details><summary><b>Rules for a coding agent</b></summary>

[CLAUDE.md](CLAUDE.md) lists the rules any coding agent follows here, each pointing at the code or test that enforces
it, and `tests/test_house_rules.py` fails if one of those references disappears. A hook (`tools/guard.py`) stops the
agent before it edits the eval sets or the gate, writes a line to the operations ledger by hand, or sets the variables
that connect a client or switch to the paid model. It is a seatbelt, not a security boundary. CI and review are what stop a bad change.

</details>

<details><summary><b>Where things are</b></summary>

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
| `CLAUDE.md`, `tools/guard.py`, `tests/test_house_rules.py` | Rules for a coding agent, the hook that backs them and the test that keeps them honest |\n| `tools/readme_art.py`, `docs/readme/` | The images in this README, drawn from the same figures as the demo; `--check` runs in CI |

</details>

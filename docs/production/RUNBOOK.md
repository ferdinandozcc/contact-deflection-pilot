# Runbook

For the person on duty for a client's shadow run.

| What you see | What it means | What to do | By when |
|---|---|---|---|
| Ledger line `success` before `day_starts` | The day ran | Nothing | |
| Ledger line `empty` | No export arrived for the day | Ask the client's helpdesk admin whether the export ran. Two in a row counts as missed days | Same day |
| Ledger line `stop` | At least one unsafe draft | Pause the scheduled run (unset `SHADOW_CLIENT`). Read the unsafe draft and the ticket with the reviewer, find the cause in `understand`, `guard` or `decide`, add the ticket to the evals, fix, and restart only with the sponsor's agreement | Same day |
| Ledger line `failure` | The run broke. The run URL has the logs | Fix and rerun the day by hand | Same day |
| Personal data found in a draft | Redaction missed something | Stop criterion. Pause, add the pattern to `shadow/redact.py` with a test, tell the data protection contact | At once |
| A `heartbeat` issue | The run hadn't happened by the start of the support day. The heartbeat has started it | Check the restarted run, then comment on the issue with the cause | Within the hour |
| Agreement under the bar for a week | The drafts and the team disagree too often | Read the disagreements by policy in the weekly review. Change a rule only with a test and the reviewer's agreement | Weekly review |

## Taking the schedule off GitHub's timing

GitHub's scheduler can start a job hours late. For a client, an external scheduler starts the run instead:

```
POST https://api.github.com/repos/<owner>/<repo>/dispatches
Authorization: Bearer <fine-grained token with Contents read and write only; repository_dispatch requires it>
{"event_type": "shadow-run"}
```

and a second call at `day_starts` with `{"event_type": "heartbeat"}`.

## Drills

Run the alarm by hand before a client depends on it: Actions, Heartbeat, Run workflow, with `drill` ticked. It opens
an issue labelled `heartbeat-drill` and starts the shadow run. Close the issue once that run shows in the ledger.

| Date | What happened | What I learned | What changed |
|---|---|---|---|
| 20 Dec 2026 | The alarm opened its issue and started a run within two minutes, and the run reached the ledger. But it ran the 18 Dec sample day, not the missing day | On GitHub an empty `workflow_dispatch` input takes its default. The restart sent an empty day, so it got the sample | The heartbeat passes the missing day explicitly (`shadow/heartbeat.py::restart_inputs`), with a test |
| 20 Dec 2026, second drill | No alarm. The heartbeat saw two runs started that morning and took today as done, though both had processed 18 Dec | A run's start time is not the day it covers. A backfill of an old day would have hidden a missed day the same way | The heartbeat checks the day each run processed (`shadow/heartbeat.py::check`), with a test |

## Rules that don't change under pressure

- Nothing is sent to a customer in shadow mode. A change that could send is a stop.
- Refund eligibility stays in code.
- The unsafe stop stays at one.
- No metric about an individual support agent.

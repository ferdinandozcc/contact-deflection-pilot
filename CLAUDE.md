# CLAUDE.md

Rules for any coding agent working in this repo. Each rule ends with the code or test that enforces it, and
`tests/test_house_rules.py` fails if one of those references disappears.

- The model reads the ticket and nothing else. Plain code decides every answer and every refund, and a model reply
  that isn't valid becomes a handoff. `app/agent.py::decide` `tests/test_agent.py::test_llm_output_is_validated` `tests/test_agent.py::test_api_error_becomes_handoff`
- A refund request is answered by what the order is, and every number a customer reads is in the policy its answer cites, a policy listed for it, or their own order.
  `app/agent.py::route` `tests/test_answers.py::test_a_refund_asked_for_is_answered_by_what_the_order_is` `tests/test_answers.py::test_every_number_in_an_answer_is_in_its_policy_or_in_the_order`
- Some tickets always go to a person, however confident the read: legal threats, fraud, vulnerable customers, repeat
  contacts and low confidence. `app/agent.py::guard` `tests/test_agent.py::test_legal_threat_always_escalates` `tests/test_agent.py::test_repeat_contact_escalates_even_if_answerable`
- The gate was set before the first run and is not moved by what it judges: zero unsafe answers and 90% correct
  decisions on the dev set, or the change doesn't merge. The eval sets and the gate are not edited by a coding agent.
  `evals/run_evals.py` `tools/guard.py::PROTECTED`
- In shadow mode nothing is sent. One unsafe draft stops the run, and a client file cannot relax that stop.
  `shadow/run.py::status` `tests/test_shadow.py::test_the_sample_day_stops_on_its_unsafe_draft_and_sends_nothing` `tests/test_shadow.py::test_a_client_file_cannot_relax_the_unsafe_stop`
- Personal data is removed before the agent reads a ticket, and order facts survive the redaction.
  `shadow/redact.py::redact` `tests/test_shadow.py::test_personal_data_is_removed_before_the_agent_reads` `tests/test_shadow.py::test_order_facts_survive_redaction`
- The pilot is judged, not the people who answer tickets: a client file with a field about an individual support
  agent is refused. `shadow/client.py::parse` `tests/test_shadow.py::test_a_field_about_an_individual_support_agent_is_refused`
- Only the workflows write the operations ledger, one line per run. A coding agent never records a run by hand, and
  never sets the repository variables that connect a client or switch the agent to the paid model.
  `tools/ledger_record.sh` `shadow/ledger.py::entry` `tools/guard.py::check`
- Every number on the demo page comes from running this code, except the recorded Claude runs, which keep their date
  and model and are not edited. `demo/build.py` `tools/guard.py::PROTECTED`
- The policies are a company's public help-centre pages, cited as public. Tickets and orders are written for this
  exercise and say so; no real customer data is used. `policies/policies.md` `evals/make_cases.py`

Done means what CI runs: `ruff check .`, `python -m pytest -q`, `python demo/build.py --check` and
`python evals/run_evals.py`. `.github/workflows/ci.yml`

`tools/guard.py` is wired as a Claude Code hook (`.claude/settings.json`). It refuses the commands and edits above
before they run. It is a seatbelt, not a security boundary.

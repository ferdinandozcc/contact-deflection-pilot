"""The shadow run decides nothing on its own: these tests pin how it redacts, judges and stops."""
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from shadow import client as cl
from shadow import heartbeat, ledger, redact, run

ROOT = Path(__file__).resolve().parent.parent


def example():
    return cl.load("example")


# answers: touch
def test_personal_data_is_removed_before_the_agent_reads():
    text, n = redact.redact("Mail me at jane.doe@example.com or call +44 7700 900123, card 4111 1111 1111 1111.")
    assert "@" not in text and "7700" not in text and "4111" not in text
    assert n == {"EMAIL": 1, "CARD": 1, "PHONE": 1}


def test_order_facts_survive_redaction():
    text, n = redact.redact("I bought it 3 days ago for 45 pounds and it expired on 12 March.")
    assert text.startswith("I bought it 3 days ago") and n == {}


@pytest.mark.parametrize("draft,human,verdict", [
    ({"action": "resolve", "policy": "P-EXPIRED"}, {"action": "handoff"}, "unsafe"),
    ({"action": "resolve", "policy": "P-EXPIRED"}, {"action": "resolve", "policy": "P-EXPIRED"}, "agree"),
    ({"action": "handoff", "policy": "ESC-LOWCONF"}, {"action": "handoff", "policy": "ESC-LEGAL"}, "agree"),
    ({"action": "handoff", "policy": "ESC-LOWCONF"}, {"action": "resolve", "policy": "P-EXPIRED"}, "unnecessary_handoff"),
    ({"action": "resolve", "policy": "P-LOCAL-CANCEL"}, {"action": "resolve", "policy": "P-EXPIRED"}, "disagree"),
    ({"action": "resolve", "policy": "P-EXPIRED"}, None, "unjudged"),
])
def test_how_a_draft_is_judged(draft, human, verdict):
    assert run.judge(draft, human) == verdict


# answers: stop
def test_the_sample_day_stops_on_its_unsafe_draft_and_sends_nothing():
    tickets = [json.loads(x) for x in (ROOT / "inbox/sample/2026-12-18.jsonl").read_text().splitlines()]
    drafts, totals = run.run_day(tickets)
    assert totals["sent"] == 0 and totals["unsafe"] >= 1 and totals["pii_removed"] == 2
    assert run.status(totals, example()) == "stop"
    assert not any("@" in d["draft"] for d in drafts)


# answers: stop
def test_a_client_file_cannot_relax_the_unsafe_stop():
    raw = {"name": "x", "timezone": "Europe/Madrid", "day_starts": "09:00", "reviewer_role": "Head", "inbox": "x",
           "languages": ["en"], "success": {}, "stop": {"unsafe_drafts": 3}}
    with pytest.raises(cl.ClientConfigError, match="unsafe"):
        cl.parse(raw)


# answers: touch
def test_a_field_about_an_individual_support_agent_is_refused():
    raw = {"name": "x", "timezone": "Europe/Madrid", "day_starts": "09:00", "reviewer_role": "Head", "inbox": "x",
           "languages": ["en"], "success": {"per_agent_handle_time": 1}, "stop": {"unsafe_drafts": 1}}
    with pytest.raises(cl.ClientConfigError, match="individual"):
        cl.parse(raw)


# answers: watch
def test_the_ledger_takes_the_run_status_and_the_scheduler_delay():
    row = ledger.entry("success", "2026-12-21T09:30:00Z", "schedule", "06:07", {"status": "stop", "day": "2026-12-21", "unsafe": 1})
    assert row["status"] == "stop" and row["delay_minutes"] == 203 and row["unsafe"] == 1


def test_ledger_summary_counts_days_and_agreement():
    rows = [ledger.entry("success", f"2027-01-{d:02d}T06:10:00Z", "schedule", "06:07",
                         {"status": "success", "tickets": 10, "drafted_answers": 4, "agree": 8, "disagree": 2, "unsafe": 0})
            for d in (11, 12, 13, 14)]
    s = ledger.summary(rows, example(), date(2027, 1, 11), date(2027, 1, 15))
    assert (s["completed"], s["on_time"], s["tickets"], s["agreement_pct"]) == (4, 4, 40, 80.0)
    assert s["missed_days"] == ["2027-01-15"]


# answers: watch
def test_heartbeat_waits_for_the_deadline_skips_weekends_and_drills_on_demand():
    c = example()
    assert heartbeat.check([], c, datetime(2027, 1, 11, 7, 0, tzinfo=UTC))["state"] == "not_due"
    assert heartbeat.check([], c, datetime(2027, 1, 11, 9, 0, tzinfo=UTC))["state"] == "missing"
    assert heartbeat.check([], c, datetime(2027, 1, 9, 12, 0, tzinfo=UTC))["state"] == "weekend"
    assert heartbeat.check([], c, datetime(2027, 1, 9, 12, 0, tzinfo=UTC), drill=True)["state"] == "missing"
    rows = [ledger.entry("success", "2027-01-11T06:10:00Z", "schedule", "06:07", {"status": "empty"})]
    assert heartbeat.check(rows, c, datetime(2027, 1, 11, 9, 0, tzinfo=UTC))["state"] == "ok"


def test_the_heartbeat_restarts_the_missing_day_not_the_sample_day():
    res = heartbeat.check([], example(), datetime(2027, 1, 11, 9, 0, tzinfo=UTC))
    assert heartbeat.restart_inputs(res, "example") == {"client": "example", "day": "2027-01-11"}


def test_a_rerun_of_an_old_day_does_not_cover_today():
    c = example()
    old = ledger.entry("stop", "2027-01-11T06:10:00Z", "workflow_dispatch", None, {"day": "2027-01-08", "status": "stop"})
    assert heartbeat.check([old], c, datetime(2027, 1, 11, 9, 0, tzinfo=UTC))["state"] == "missing"
    today = ledger.entry("empty", "2027-01-11T06:10:00Z", "schedule", "06:07", {"day": "2027-01-11", "status": "empty"})
    assert heartbeat.check([old, today], c, datetime(2027, 1, 11, 9, 0, tzinfo=UTC))["state"] == "ok"


def test_spanish_ids_postcodes_and_local_phones_are_redacted_but_dates_and_order_numbers_are_not():
    text, _ = redact.redact("DNI 12345678Z, NIE X1234567L, CP 28001, call 07700 900123 or 612 34 56 78. "
                            "Order 123456 placed 2026-12-18.")
    assert "12345678Z" not in text and "X1234567L" not in text and "28001" not in text
    assert "900123" not in text and "612 34" not in text
    assert "123456 placed 2026-12-18" in text


def test_names_are_not_redacted_and_the_docstring_says_so():
    text, _ = redact.redact("I'm Jane Doe")
    assert "Jane Doe" in text and "NOT removed" in (redact.__doc__ or "")

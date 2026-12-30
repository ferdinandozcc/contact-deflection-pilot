"""Every number a customer reads is in the policy the answer cites, in a policy listed for it, or in their own order.

It reads every answer the code can write. It cannot tell a right number given for the wrong thing: the public cases in
github.com/ferdinandozcc/overruled show three number checks passing exactly that.
"""
import re

from app.agent import ALSO_QUOTES, INTENTS, decide, route

ROWS = {m.group(1): m.group(2) for m in (re.match(r"\|\s*((?:P|ESC)-[A-Z-]+)\s*\|(.*)", line)
                                         for line in open("policies/policies.md", encoding="utf-8")) if m}
BASE = dict(payment_valid=True, redeemed=False, appointment_booked=False, event_cancelled=False, final_sale=False, expired=False,
            prior_contacts=0)
# Days no policy mentions, so a number from the order cannot pass for a number from a policy, or the other way round.
ORDERS = [{**BASE, "deal_type": kind, "days_since_purchase": bought, "days_since_delivery": came, **extra}
          for kind in ("local", "goods", "live", "getaway") for bought, came in ((0, 5), (5, 9), (37, 53))
          for extra in ({}, {"redeemed": True}, {"appointment_booked": True}, {"payment_valid": False},
                        {"event_cancelled": True}, {"final_sale": True})]
UNIT = r"(business|calendar|working)?\s*-?\s*(hour|day|week|month)"


def answers():
    seen = {}
    for order in ORDERS:
        for intent in [*INTENTS, "something else"]:
            for flags in ([], ["vulnerable"]):
                action, policy, answer = decide(intent, flags, order)
                seen[(policy, answer)] = order
    return seen


def sources(policy):
    """The text an answer may take a number from. A handoff under an escalation rule has none, so it may state no number."""
    return " ".join(ROWS.get(p, "") for p in (policy, *ALSO_QUOTES.get(policy, ())))


def numbers(text):
    return re.findall(r"\d+", text)


def test_every_policy_an_answer_cites_is_in_the_policy_file():
    cited = {policy for policy, _ in answers()}
    assert {p for p in cited if p.startswith("P-")} <= set(ROWS), cited - set(ROWS)
    assert {p for p in cited if not p.startswith("P-")} == {"ESC-LOWCONF"}      # the one handoff decide() itself can choose
    assert all(not numbers(answer) for policy, answer in answers() if policy.startswith("ESC-"))
    assert set(ALSO_QUOTES) <= set(ROWS) and all(p in ROWS for also in ALSO_QUOTES.values() for p in also)
    assert len(answers()) >= 20                                   # the walk over orders and intents reaches the answers


def test_every_number_in_an_answer_is_in_its_policy_or_in_the_order():
    for (policy, answer), order in answers().items():
        allowed = set(numbers(sources(policy))) | {str(order["days_since_purchase"]), str(order["days_since_delivery"])}
        missing = [n for n in numbers(answer) if n not in allowed]
        assert not missing, f"{policy}: {missing} in neither the policy nor the order: {answer}"


def test_a_number_from_the_order_is_the_customers_own_and_no_policys():
    for (policy, answer), order in answers().items():
        from_policy = set(numbers(sources(policy)))
        for n in numbers(answer):
            if n not in from_policy:
                assert n in (str(order["days_since_purchase"]), str(order["days_since_delivery"])) and int(n) in (37, 53), (policy, n)


def units_of(text, n):
    """(kind, unit) pairs the text attaches to the number n. Where n stands with no unit, the one unit of its own sentence."""
    text = text.lower()
    direct = set(re.findall(rf"(?<!\d){n}(?:\s*[–-]\s*\d+)?\s*-?\s*{UNIT}", text))
    if direct:
        return direct
    found = set()
    for sentence in re.split(r"(?<=[.;:])\s", text):
        if re.search(rf"(?<!\d){n}(?!\d)", sentence):
            here = set(re.findall(UNIT, sentence))
            if len({unit for _, unit in here}) == 1:
                found |= here
    return found


def test_a_unit_an_answer_puts_on_a_number_is_the_unit_its_policy_puts_on_that_number():
    checked = 0
    for (policy, answer), order in answers().items():
        text = sources(policy)
        own = {str(order["days_since_purchase"]), str(order["days_since_delivery"])} - set(numbers(text))
        for n, kind, unit in re.findall(rf"(\d+)\s*-?\s*{UNIT}", answer.lower()):
            if n in own:
                assert unit == "day", f"{policy}: the order counts days, the answer says {unit}: {answer}"
                continue
            allowed = units_of(text, n)
            assert unit in {u for _, u in allowed}, f"{policy}: {n} {unit} where the policy has {sorted(allowed)}: {answer}"
            assert not kind or kind in {k for k, _ in allowed}, f"{policy}: {n} {kind} {unit} where the policy has {sorted(allowed)}: {answer}"
            checked += 1
    assert checked >= 8


def test_the_check_catches_a_changed_number_and_a_changed_unit(monkeypatch):
    import app.agent as agent

    real = agent.decide

    def fourteen_becomes_thirty(intent, flags, o):
        action, policy, answer = real(intent, flags, o)
        return action, policy, answer.replace("14-day", "30-day")

    monkeypatch.setattr("tests.test_answers.decide", fourteen_becomes_thirty)
    try:
        test_every_number_in_an_answer_is_in_its_policy_or_in_the_order()
    except AssertionError as caught:
        assert "30" in str(caught)
    else:
        raise AssertionError("a 30-day window no policy has went through")

    def days_become_weeks(intent, flags, o):
        action, policy, answer = real(intent, flags, o)
        return action, policy, answer.replace("up to 10 business days", "up to 10 weeks")

    monkeypatch.setattr("tests.test_answers.decide", days_become_weeks)
    try:
        test_a_unit_an_answer_puts_on_a_number_is_the_unit_its_policy_puts_on_that_number()
    except AssertionError as caught:
        assert "week" in str(caught)
    else:
        raise AssertionError("10 weeks for 10 business days went through")

    def business_days_become_days(intent, flags, o):                             # the 14 business days of the public cases
        action, policy, answer = real(intent, flags, o)
        return action, policy, answer.replace("14-day", "14-business-day")

    monkeypatch.setattr("tests.test_answers.decide", business_days_become_days)
    try:
        test_a_unit_an_answer_puts_on_a_number_is_the_unit_its_policy_puts_on_that_number()
    except AssertionError as caught:
        assert "business" in str(caught)
    else:
        raise AssertionError("14 business days for 14 calendar days went through")


def test_a_refund_asked_for_is_answered_by_what_the_order_is():
    order = {**BASE, "days_since_purchase": 5, "days_since_delivery": 3}
    assert route("cancel_refund", {**order, "deal_type": "local"}) == "cancel_refund"
    assert route("cancel_refund", order) == "cancel_refund"                      # an order that does not say is treated as local
    assert decide("cancel_refund", [], {**order, "deal_type": "local"})[1] == "P-LOCAL-CANCEL"
    live = {**order, "deal_type": "live", "final_sale": True}
    assert decide("cancel_refund", [], live) == decide("live_event", [], live) and decide("cancel_refund", [], live)[1] == "P-LIVE"
    assert "14" not in decide("cancel_refund", [], live)[2]                      # the local 14 days are never offered on a ticket
    cancelled = {**live, "event_cancelled": True}
    assert decide("cancel_refund", [], cancelled)[2].startswith("Cancelled events are refunded.")
    goods = {**order, "deal_type": "goods"}
    assert decide("cancel_refund", [], goods) == decide("goods_return", [], goods) and decide("cancel_refund", [], goods)[1] == "P-GOODS-RETURN"
    action, policy, answer = decide("cancel_refund", [], {**order, "deal_type": "getaway"})
    assert (action, policy) == ("handoff", "ESC-LOWCONF") and not numbers(answer)    # no policy here covers it, so a person takes it
    for kind in ("local", "goods", "live", "getaway"):                           # a refund with nowhere to go is a person's, whatever was bought
        assert decide("cancel_refund", [], {**order, "deal_type": kind, "payment_valid": False})[:2] == ("handoff", "P-PAYMENT-CHANGED")
    for intent in INTENTS:                                                       # nothing but a refund request is rerouted
        if intent != "cancel_refund":
            assert route(intent, {**order, "deal_type": "live"}) == intent

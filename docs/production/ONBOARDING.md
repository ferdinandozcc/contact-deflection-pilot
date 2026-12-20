# Onboarding a client inbox

Week 0. No ticket is read until every box is ticked.

## Agreement

- [ ] A data processing agreement with the client: what is read, where it is processed, how long drafts are kept and how they are deleted.
- [ ] In Claude mode, the model provider's terms checked with the client: no training on their data, and the processing region. Keyword mode sends nothing outside the repository.
- [ ] A sponsor who decides at the end of week 4, and a data protection contact who can stop the run at any time.
- [ ] A private repository per client. The sample in this public repository is synthetic.

## The daily export

- [ ] The client's helpdesk exports the day's closed tickets once a day into `inbox/<client>/<YYYY-MM-DD>.jsonl`, one ticket per line.
- [ ] Each line holds the ticket text, the order facts the policies need (deal type, days since purchase, redeemed, appointment booked, expired, final sale, payment valid, event cancelled, days since delivery, prior contacts) and what the team did (`human.action` and `human.policy`).
- [ ] No customer name, email, phone, address or payment detail in the export. Redaction is a second line of defence, not the first.
- [ ] No support agent's name or id. The pilot is judged, not the people who answer tickets.

## What the agent reads, and what it never does

| Reads | Never |
|---|---|
| The ticket text after redaction, and the order facts listed above | Sends a message, changes an order, issues a refund, or reads anything outside the day's file |

Refund eligibility is decided by code from the order facts, never by the model. That rule comes from the pilot and
doesn't change in shadow mode.

## Before the first run

- [ ] `clients/<client>.toml` written from `clients/example.toml`, every number in `[success]` and `[stop]` agreed with the sponsor. The loader refuses an unsafe stop above 1.
- [ ] Repository variable `SHADOW_CLIENT` set to the file's name. `AGENT_MODE` left at keywords until the sponsor agrees to Claude mode.
- [ ] Baseline: today's handling time and first-contact resolution for the ticket types in scope, from the client's own reports.
- [ ] One run by hand on yesterday's export, read with the reviewer.

## At the end

- [ ] Ledger summary against the criteria, shared with the sponsor.
- [ ] If the client stops: export switched off, drafts and ledger deleted as the agreement says, deletion confirmed in writing.

"""Personal data is removed from a ticket before the agent or any model reads it.

The agent needs the request, not the person. Emails, phone numbers, card and IBAN numbers and postcodes are replaced
with a tag. What was removed is counted, never stored. Order facts (dates, deal type, redeemed or not) come from the
order record, not from the text, so nothing the policy needs is lost.
"""
from __future__ import annotations

import re

PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("PHONE", re.compile(r"(?<![\w])\+?\d[\d ()-]{7,}\d\b")),
    ("POSTCODE_UK", re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}\b")),
]


def redact(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    for tag, rx in PATTERNS:
        text, n = rx.subn(f"[{tag}]", text)
        if n:
            counts[tag] = counts.get(tag, 0) + n
    return text, counts

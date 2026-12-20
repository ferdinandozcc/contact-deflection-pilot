"""Personal data is removed from a ticket before the agent or any model reads it.

The agent needs the request, not the person. Pattern-based: emails, phone numbers, card and IBAN numbers, Spanish
DNI/NIE and UK and Spanish postcodes are replaced with a tag. Names and street addresses are NOT removed; add an
NER step and a redaction eval before real client data. What was removed is counted, never stored. Order facts (dates, deal type, redeemed or not) come from the
order record, not from the text, so nothing the policy needs is lost.
"""
from __future__ import annotations

import re

PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("IBAN", re.compile(r"\b[A-Za-z]{2}\d{2}(?:\s?[A-Za-z0-9]{4}){3,7}(?:\s?[A-Za-z0-9]{1,3})?\b")),
    ("DNI_NIE", re.compile(r"\b[XYZxyz]?\d{7,8}[-\s]?[A-Za-z]\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("PHONE", re.compile(r"(?<![\w-])(?:\+\d{1,3}[\s.]?\d(?:[\s.]?\d){7,11}|0\d{2,4}[\s.]?\d{3}[\s.]?\d{3,4}|[6789]\d{2}(?:[\s.]?\d{2,3}){2,3})\b(?!-)")),
    ("POSTCODE_UK", re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}\b")),
    ("POSTCODE_ES", re.compile(r"(?i)\b(?:CP|C\.P\.|c[oó]digo postal)[:\s]*(?:0[1-9]|[1-4]\d|5[0-2])\d{3}\b")),
]


def redact(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    for tag, rx in PATTERNS:
        text, n = rx.subn(f"[{tag}]", text)
        if n:
            counts[tag] = counts.get(tag, 0) + n
    return text, counts

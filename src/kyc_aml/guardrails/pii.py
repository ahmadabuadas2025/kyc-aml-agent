"""PII masking: replace personal data with tokens BEFORE text goes to an LLM.

    "Pay John Doe, IBAN AE07GULF0000000001, john@x.com"
 -> "Pay PERSON_1, IBAN IBAN_1, EMAIL_1"        mapping kept locally, never sent

Data minimisation is a core privacy principle (GDPR art. 5): the model rarely needs the
real identifiers to judge risk. Masking is reversible here so reports can be un-masked
for the officer. Trade-off: counterparty names are NOT masked because sanctions
screening needs them (screening runs locally in our tool, not in the model).
"""
import re
from typing import Any

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("PHONE", re.compile(r"(?<!\w)\+?\d[\d ()-]{8,}\d\b")),
]


def _luhn(num: str) -> bool:
    digits = [int(d) for d in re.sub(r"\D", "", num)]
    checksum = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        checksum += d
    return len(digits) >= 13 and checksum % 10 == 0


class Masker:
    def __init__(self, names: list[str] | None = None):
        self.mapping: dict[str, str] = {}  # token -> original
        self._rev: dict[str, str] = {}
        self.names = sorted({n for n in (names or []) if n}, key=len, reverse=True)

    def _token(self, kind: str, value: str) -> str:
        if value not in self._rev:
            n = sum(1 for t in self.mapping if t.startswith(kind + "_")) + 1
            tok = f"{kind}_{n}"
            self.mapping[tok] = value
            self._rev[value] = tok
        return self._rev[value]

    def mask_text(self, text: str) -> str:
        for name in self.names:
            text = re.sub(re.escape(name), lambda m: self._token("PERSON", m.group(0)), text,
                          flags=re.I)
        for kind, pat in PATTERNS:
            def repl(m: re.Match, kind=kind) -> str:
                if kind == "CARD" and not _luhn(m.group(0)):
                    return m.group(0)  # long number but not a card (e.g. an amount or id)
                return self._token(kind, m.group(0))
            text = pat.sub(repl, text)
        return text

    def mask(self, obj: Any) -> Any:
        if isinstance(obj, str):
            return self.mask_text(obj)
        if isinstance(obj, dict):
            return {k: self.mask(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.mask(v) for v in obj]
        return obj

    def unmask(self, obj: Any) -> Any:
        if isinstance(obj, str):
            for tok in sorted(self.mapping, key=len, reverse=True):
                obj = obj.replace(tok, self.mapping[tok])
            return obj
        if isinstance(obj, dict):
            return {k: self.unmask(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.unmask(v) for v in obj]
        return obj

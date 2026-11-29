"""Standard reference code sets.

Every bank uses its own codes ("W", "WIRE", "SWIFT" all mean a wire transfer).
We resolve them to ONE standard set so rules, RAG and agents only learn one vocabulary.
Small subsets here for learning; production would load full ISO tables (e.g. pycountry).
"""
from enum import Enum

# ISO 3166-1 alpha-2 (subset)
COUNTRIES = {
    "US", "GB", "DE", "FR", "AE", "SA", "JO", "EG", "TR", "CN", "IN", "PK",
    "NG", "RU", "IR", "KP", "MM", "PA", "KY", "VG", "CH", "SG", "HK", "MX",
}

# ISO 4217 (subset)
CURRENCIES = {"USD", "EUR", "GBP", "AED", "SAR", "JOD", "EGP", "TRY", "CNY", "INR", "CHF", "SGD"}

# ILLUSTRATIVE ONLY. Real lists (FATF grey/black list, internal risk appetite) change
# several times a year and must come from a maintained source, never be hard-coded.
HIGH_RISK_COUNTRIES = {"IR", "KP", "MM"}


class Channel(str, Enum):
    wire = "wire"
    card = "card"
    cash = "cash"
    ach = "ach"
    internal = "internal"


class Direction(str, Enum):
    inbound = "inbound"
    outbound = "outbound"


class CustomerType(str, Enum):
    individual = "individual"
    business = "business"

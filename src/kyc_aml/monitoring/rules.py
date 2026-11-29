"""Rules engine: deterministic transaction monitoring that raises ALERTS.

Why rules before AI? Regulators expect explainable, reproducible detection. Rules find
candidates cheaply; the LLM agents (Stages 5-6) investigate and explain them.
Each rule cites the policy section it implements (data/policies/01-aml-policy.md §3).
"""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from pydantic import BaseModel

from kyc_aml.domain.models import Transaction
from kyc_aml.domain.reference import HIGH_RISK_COUNTRIES

CTR_THRESHOLD = Decimal(10000)
STRUCTURING_LOW = Decimal(9000)
LARGE_WIRE = Decimal(25000)


class Alert(BaseModel):
    alert_id: str
    rule_id: str
    account_id: str
    transaction_ids: list[str]
    description: str
    policy_ref: str


def rule_structuring(txns: list[Transaction]) -> list[Alert]:
    """3+ cash deposits between 9,000 and 9,999 on one account within 7 days."""
    by_acct: dict[str, list[Transaction]] = defaultdict(list)
    for t in txns:
        if t.channel.value == "cash" and t.direction.value == "inbound" \
                and STRUCTURING_LOW <= t.amount < CTR_THRESHOLD:
            by_acct[t.account_id].append(t)
    alerts = []
    for acct, ts in by_acct.items():
        ts.sort(key=lambda t: t.booked_at)
        for i in range(len(ts)):
            window = [t for t in ts[i:] if t.booked_at - ts[i].booked_at <= timedelta(days=7)]
            if len(window) >= 3:
                ids = [t.transaction_id for t in window]
                alerts.append(Alert(
                    alert_id=f"STRUCT-{acct}-{ids[0]}", rule_id="STRUCTURING", account_id=acct,
                    transaction_ids=ids,
                    description=f"{len(ids)} cash deposits between 9,000 and 9,999 within 7 days",
                    policy_ref="01-aml-policy §3 Transaction monitoring thresholds"))
                break
    return alerts


def rule_large_new_wire(txns: list[Transaction], threshold: Decimal = LARGE_WIRE) -> list[Alert]:
    """Outbound wire >= threshold (default 25,000) to a counterparty never paid before."""
    seen: dict[str, set[str]] = defaultdict(set)
    alerts = []
    for t in sorted(txns, key=lambda t: t.booked_at):
        if t.channel.value != "wire" or t.direction.value != "outbound" or not t.wire:
            continue
        cp = (t.wire.counterparty_name or "?").lower()
        if t.amount >= threshold and cp not in seen[t.account_id]:
            alerts.append(Alert(
                alert_id=f"WIRE-{t.transaction_id}", rule_id="LARGE_NEW_COUNTERPARTY_WIRE",
                account_id=t.account_id, transaction_ids=[t.transaction_id],
                description=f"Outbound wire {t.amount} {t.currency} to new counterparty "
                            f"{t.wire.counterparty_name} ({t.destination_country})",
                policy_ref="01-aml-policy §3 Transaction monitoring thresholds"))
        seen[t.account_id].add(cp)
    return alerts


def rule_high_risk_country(txns: list[Transaction]) -> list[Alert]:
    return [Alert(
        alert_id=f"HRC-{t.transaction_id}", rule_id="HIGH_RISK_JURISDICTION",
        account_id=t.account_id, transaction_ids=[t.transaction_id],
        description=f"Transaction involves high-risk jurisdiction "
                    f"{t.origin_country}->{t.destination_country}",
        policy_ref="01-aml-policy §3 Transaction monitoring thresholds")
        for t in txns if {t.origin_country, t.destination_country} & HIGH_RISK_COUNTRIES]


def rule_ctr(txns: list[Transaction]) -> list[Alert]:
    return [Alert(
        alert_id=f"CTR-{t.transaction_id}", rule_id="CTR_REQUIRED", account_id=t.account_id,
        transaction_ids=[t.transaction_id],
        description=f"Cash transaction {t.amount} {t.currency} requires a CTR",
        policy_ref="01-aml-policy §3 Transaction monitoring thresholds")
        for t in txns if t.channel.value == "cash" and t.amount >= CTR_THRESHOLD]


def run_rules(txns: list[Transaction], overrides: dict[str, float] | None = None) -> list[Alert]:
    """Run every rule. `overrides` = per-tenant thresholds from tenant.yaml (Stage 11)."""
    o = overrides or {}
    large = Decimal(str(o.get("large_wire_threshold", LARGE_WIRE)))
    return (rule_structuring(txns) + rule_large_new_wire(txns, large)
            + rule_high_risk_country(txns) + rule_ctr(txns))

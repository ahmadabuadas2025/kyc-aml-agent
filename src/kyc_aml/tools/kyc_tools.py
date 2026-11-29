"""Investigation tools: plain Python functions an agent can call.

The SAME functions are exposed three ways (one implementation, many front doors):
  1. directly in Python (tests, LangGraph nodes)
  2. as an MCP server (kyc_aml.mcp_server) for any MCP client: Claude Desktop, Claude Code, ...
  3. as in-process tools for the Claude Agent SDK (kyc_aml.agents.tool_agent)
Tools are READ-ONLY on purpose: an investigating agent should never change data.
"""
import csv
import re
from collections.abc import Callable
from datetime import timedelta
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from kyc_aml.rag.store import PolicyStore
from kyc_aml.store.db import CustomerRow, TransactionRow, account_transactions

SANCTIONS_FILE = Path("data/reference/sanctions.csv")
LEGAL_SUFFIXES = r"\b(llc|ltd|limited|fze|fzco|inc|co|corp|plc|gmbh|sa)\b"


def normalize_name(name: str) -> str:
    n = re.sub(r"[^a-z0-9 ]", "", name.lower())
    n = re.sub(LEGAL_SUFFIXES, "", n.replace("f z e", "fze"))
    return re.sub(r"\s+", " ", n).strip()


class KycTools:
    def __init__(self, session_factory: Callable[[], Session], policy_store: PolicyStore | None,
                 tenant_id: str = "demo-bank"):
        self.session_factory = session_factory
        self.policy_store = policy_store
        self.tenant_id = tenant_id

    def get_transaction(self, transaction_id: str) -> dict[str, Any]:
        with self.session_factory() as s:
            row = s.get(TransactionRow, (self.tenant_id, transaction_id))
            return row.to_model().model_dump(mode="json") if row else {"error": "not found"}

    def get_customer_profile(self, account_id: str) -> dict[str, Any]:
        with self.session_factory() as s:
            row = s.scalar(select(CustomerRow).where(
                CustomerRow.tenant_id == self.tenant_id, CustomerRow.account_id == account_id))
            if not row:
                return {"error": "no customer for account"}
            return {"customer_id": row.customer_id, "name": row.name, "type": row.customer_type,
                    "country": row.country, "risk_rating": row.risk_rating, **row.profile}

    def get_account_activity(self, account_id: str, days: int = 30) -> dict[str, Any]:
        """Summary + list of the account's transactions in the last `days` of data."""
        with self.session_factory() as s:
            txns = account_transactions(s, account_id, self.tenant_id)
        if not txns:
            return {"account_id": account_id, "count": 0, "transactions": []}
        end = txns[-1].booked_at
        recent = [t for t in txns if t.booked_at >= end - timedelta(days=days)]
        total_in = sum(t.amount for t in recent if t.direction.value == "inbound")
        total_out = sum(t.amount for t in recent if t.direction.value == "outbound")
        return {
            "account_id": account_id, "days": days, "count": len(recent),
            "total_inbound": str(total_in), "total_outbound": str(total_out),
            "by_channel": {c: sum(1 for t in recent if t.channel.value == c)
                           for c in sorted({t.channel.value for t in recent})},
            "transactions": [
                {"id": t.transaction_id, "date": t.booked_at.isoformat(), "amount": str(t.amount),
                 "currency": t.currency, "dir": t.direction.value, "channel": t.channel.value,
                 "to": t.destination_country, "desc": t.description}
                for t in recent[-25:]
            ],
        }

    def screen_sanctions(self, name: str, threshold: float = 0.85) -> dict[str, Any]:
        """Fuzzy match a name against the (synthetic) sanctions list."""
        target = normalize_name(name)
        matches = []
        with SANCTIONS_FILE.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                score = SequenceMatcher(None, target, normalize_name(r["name"])).ratio()
                if score >= threshold:
                    matches.append({**r, "score": round(score, 3)})
        return {"query": name, "potential_matches": sorted(matches, key=lambda m: -m["score"]),
                "note": "A potential match needs human confirmation; never auto-clear or auto-confirm."}

    def search_policy(self, question: str, k: int = 3) -> dict[str, Any]:
        if self.policy_store is None:
            return {"error": "policy store not configured"}
        hits = self.policy_store.search(question, k=k, tenant_id=self.tenant_id)
        return {"results": [{"chunk_id": h.chunk.chunk_id, "doc": h.chunk.doc_title,
                             "section": h.chunk.section, "text": h.chunk.text,
                             "score": round(h.score, 3)} for h in hits]}


TOOL_SPECS = {
    "get_transaction": ("Get one transaction by id (canonical model).",
                        {"transaction_id": str}),
    "get_customer_profile": (
        "Get the KYC profile (risk rating, expected volume, business) of the account's customer.",
        {"account_id": str},
    ),
    "get_account_activity": ("Summarize an account's recent transactions.",
                             {"account_id": str, "days": int}),
    "screen_sanctions": ("Fuzzy-screen a person or company name against the sanctions list.",
                         {"name": str}),
    "search_policy": ("Search the bank's AML policies. Use it to cite the rule you rely on.",
                      {"question": str}),
}

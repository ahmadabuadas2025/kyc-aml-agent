"""Append-only, tamper-evident audit log.

Each entry stores the hash of the previous entry (a hash chain, like a mini blockchain).
Changing or deleting any old row breaks every hash after it, and verify() detects it.
Regulators require knowing WHO did WHAT, WHEN, and with WHICH model/prompt version.
"""
import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from kyc_aml.store.db import Base


class AuditRow(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime)
    tenant_id: Mapped[str] = mapped_column(String(64), index=True)
    actor: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(60))
    resource: Mapped[str] = mapped_column(String(200))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


def _digest(row: dict, prev: str) -> str:
    body = json.dumps({**row, "prev": prev}, sort_keys=True, default=str)
    return hashlib.sha256(body.encode()).hexdigest()


def log(s: Session, *, actor: str, role: str, action: str, resource: str,
        tenant_id: str = "demo-bank", details: dict | None = None) -> AuditRow:
    last = s.scalar(select(AuditRow).order_by(AuditRow.id.desc()).limit(1))
    prev = last.hash if last else "0" * 64
    row = {"ts": datetime.now(UTC).replace(tzinfo=None).isoformat(), "tenant_id": tenant_id,
           "actor": actor, "role": role, "action": action, "resource": resource,
           "details": details or {}}
    entry = AuditRow(**{**row, "ts": datetime.fromisoformat(row["ts"])}, prev_hash=prev,
                     hash=_digest(row, prev))
    s.add(entry)
    s.commit()
    return entry


def entries(s: Session, tenant_id: str | None = None, limit: int = 200) -> list[dict]:
    q = select(AuditRow).order_by(AuditRow.id.desc()).limit(limit)
    if tenant_id:
        q = q.where(AuditRow.tenant_id == tenant_id)
    return [{c.name: getattr(r, c.name) for c in AuditRow.__table__.columns} for r in s.scalars(q)]


def verify(s: Session) -> dict:
    prev = "0" * 64
    for r in s.scalars(select(AuditRow).order_by(AuditRow.id)):
        row = {"ts": r.ts.isoformat(), "tenant_id": r.tenant_id, "actor": r.actor, "role": r.role,
               "action": r.action, "resource": r.resource, "details": r.details}
        if r.prev_hash != prev or r.hash != _digest(row, prev):
            return {"valid": False, "broken_at_id": r.id}
        prev = r.hash
    return {"valid": True}

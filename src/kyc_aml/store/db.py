"""Persistence with SQLAlchemy ORM. SQLite by default, Postgres via DATABASE_URL.

Tables: customers, transactions, alerts. Canonical fields are real columns (fast filters);
subtype details and raw attributes are JSON (JSONB on Postgres).
"""
import csv
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sqlalchemy import JSON, DateTime, Numeric, String, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from kyc_aml.config import settings
from kyc_aml.domain.models import Transaction

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


class CustomerRow(Base):
    __tablename__ = "customers"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="demo-bank")
    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(200))
    customer_type: Mapped[str] = mapped_column(String(20))
    country: Mapped[str] = mapped_column(String(2))
    risk_rating: Mapped[str] = mapped_column(String(10))
    profile: Mapped[dict] = mapped_column(JsonType, default=dict)


class TransactionRow(Base):
    __tablename__ = "transactions"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="demo-bank")
    transaction_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    booked_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(3))
    direction: Mapped[str] = mapped_column(String(10))
    channel: Mapped[str] = mapped_column(String(10))
    origin_country: Mapped[str] = mapped_column(String(2))
    destination_country: Mapped[str] = mapped_column(String(2))
    description: Mapped[str] = mapped_column(String(500), default="")
    details: Mapped[dict] = mapped_column(JsonType, default=dict)  # wire / card subtype
    attributes: Mapped[dict] = mapped_column(JsonType, default=dict)

    def to_model(self) -> Transaction:
        return Transaction(
            transaction_id=self.transaction_id, account_id=self.account_id,
            booked_at=self.booked_at, amount=self.amount, currency=self.currency,
            direction=self.direction, channel=self.channel, origin_country=self.origin_country,
            destination_country=self.destination_country, description=self.description,
            attributes=self.attributes or {}, **(self.details or {}),
        )


class AlertRow(Base):
    __tablename__ = "alerts"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="demo-bank")
    alert_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    rule_id: Mapped[str] = mapped_column(String(40))
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    transaction_ids: Mapped[list] = mapped_column(JsonType)
    description: Mapped[str] = mapped_column(String(1000))
    policy_ref: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


@lru_cache
def get_engine(url: str | None = None):
    url = url or settings.database_url
    if url.startswith("sqlite:///"):
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url)
    import kyc_aml.governance.audit  # noqa: F401  (register the audit table)

    Base.metadata.create_all(engine)  # simple for learning; production would use Alembic
    return engine


def get_session() -> Session:
    return sessionmaker(get_engine(), expire_on_commit=False)()


def save_transactions(s: Session, txns: list[Transaction], tenant_id: str = "demo-bank") -> int:
    for t in txns:
        details = {}
        if t.wire:
            details["wire"] = t.wire.model_dump()
        if t.card:
            details["card"] = t.card.model_dump()
        s.merge(TransactionRow(
            tenant_id=tenant_id, transaction_id=t.transaction_id, account_id=t.account_id,
            booked_at=t.booked_at, amount=t.amount, currency=t.currency,
            direction=t.direction.value, channel=t.channel.value,
            origin_country=t.origin_country, destination_country=t.destination_country,
            description=t.description, details=details,
            attributes={k: v for k, v in t.attributes.items()},
        ))
    s.commit()
    return len(txns)


def load_customers(s: Session, path: str | Path, tenant_id: str = "demo-bank") -> int:
    n = 0
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            s.merge(CustomerRow(
                tenant_id=tenant_id, customer_id=r["customer_id"], account_id=r["account_id"],
                name=r["name"], customer_type=r["customer_type"], country=r["country"],
                risk_rating=r["risk_rating"],
                profile={"expected_monthly_volume_usd": float(r["expected_monthly_volume_usd"]),
                         "occupation_or_business": r["occupation_or_business"],
                         "pep": r["pep"] == "true"},
            ))
            n += 1
    s.commit()
    return n


def account_transactions(s: Session, account_id: str, tenant_id: str = "demo-bank") -> list[Transaction]:
    rows = s.scalars(select(TransactionRow).where(
        TransactionRow.tenant_id == tenant_id, TransactionRow.account_id == account_id,
    ).order_by(TransactionRow.booked_at))
    return [r.to_model() for r in rows]

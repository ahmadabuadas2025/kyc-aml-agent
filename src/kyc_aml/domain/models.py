"""Canonical (standard) data model.

    Customer 1--* Account 1--* Transaction
                                  |-- wire: WireDetails   (only for channel=wire)
                                  |-- card: CardDetails   (only for channel=card)
                                  '-- attributes: {...}   (bank columns we don't map yet)

Core fields are the same for every bank. Channel-specific fields live in subtypes.
Anything unmapped is kept in `attributes`, so no source data is lost.
Names follow ISO 20022 ideas (debtor/creditor, instructed amount) in a simplified form.
"""
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from kyc_aml.domain.reference import (
    COUNTRIES,
    CURRENCIES,
    Channel,
    CustomerType,
    Direction,
)


def _check_country(v: str | None) -> str | None:
    if v is not None and v not in COUNTRIES:
        raise ValueError(f"unknown ISO country code: {v!r}")
    return v


class Customer(BaseModel):
    customer_id: str
    name: str
    customer_type: CustomerType
    country: str
    attributes: dict[str, Any] = Field(default_factory=dict)

    _c = field_validator("country")(_check_country)


class Account(BaseModel):
    account_id: str
    customer_id: str
    currency: str
    opened_at: datetime | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class WireDetails(BaseModel):
    counterparty_name: str | None = None
    counterparty_bank_bic: str | None = None
    counterparty_country: str | None = None
    purpose: str | None = None

    _c = field_validator("counterparty_country")(_check_country)


class CardDetails(BaseModel):
    merchant_name: str | None = None
    mcc: str | None = Field(default=None, description="ISO 18245 merchant category code")
    merchant_country: str | None = None

    _c = field_validator("merchant_country")(_check_country)


class Transaction(BaseModel):
    transaction_id: str
    account_id: str
    booked_at: datetime
    amount: Decimal = Field(gt=0)
    currency: str
    direction: Direction
    channel: Channel
    origin_country: str
    destination_country: str
    description: str = ""
    wire: WireDetails | None = None
    card: CardDetails | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)

    _c = field_validator("origin_country", "destination_country")(_check_country)

    @field_validator("currency")
    @classmethod
    def _currency(cls, v: str) -> str:
        if v not in CURRENCIES:
            raise ValueError(f"unknown ISO currency code: {v!r}")
        return v

    @model_validator(mode="after")
    def _subtype_matches_channel(self) -> "Transaction":
        if self.wire and self.channel != Channel.wire:
            raise ValueError("wire details given but channel is not wire")
        if self.card and self.channel != Channel.card:
            raise ValueError("card details given but channel is not card")
        return self

"""Apply a MappingConfig to raw rows -> validated canonical Transactions.

Bad rows are NOT dropped silently: each one is reported with the reason,
because in compliance a missing transaction can mean a missed alert.
"""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ValidationError

from kyc_aml.domain.models import Transaction
from kyc_aml.mapping.config import MappingConfig


class RowError(BaseModel):
    row_number: int
    source_id: str | None
    errors: list[str]


class MappingResult(BaseModel):
    mapping_version: int
    transactions: list[Transaction]
    rejected: list[RowError]


def _resolve(cfg: MappingConfig, field: str, raw: Any) -> Any:
    codes = cfg.value_maps.get(field)
    if codes is None or raw is None:
        return raw
    key = str(raw).strip()
    if key not in codes:
        raise ValueError(f"{field}: no standard code for source value {key!r}")
    return codes[key]


def map_row(cfg: MappingConfig, row: dict[str, Any]) -> Transaction:
    data: dict[str, Any] = dict(cfg.defaults)
    used = set()
    for field, col in cfg.fields.items():
        used.add(col)
        value = row.get(col)
        value = value.strip() if isinstance(value, str) else value
        if field == "booked_at" and value:
            value = datetime.strptime(value, cfg.date_format)
        data[field] = _resolve(cfg, field, value)

    for target, col in cfg.subtype_fields.items():
        used.add(col)
        sub, attr = target.split(".", 1)
        if row.get(col) not in (None, ""):
            data.setdefault(sub, {})[attr] = row[col].strip()

    # Keep only the subtype that matches the channel (a card row may have empty wire columns)
    for sub in ("wire", "card"):
        if sub in data and data.get("channel") != sub:
            data.pop(sub)

    data["attributes"] = {k: v for k, v in row.items() if k not in used and v not in (None, "")}
    data["attributes"]["_mapping_version"] = cfg.version
    return Transaction.model_validate(data)


def map_rows(
    cfg: MappingConfig, rows: list[dict[str, Any]], dry_run: bool = False
) -> MappingResult:
    """dry_run=True lets a DRAFT mapping be tested on sample rows before a human approves it."""
    if cfg.status != "approved" and not dry_run:
        raise PermissionError("mapping is not approved by a human yet")
    good, bad = [], []
    id_col = cfg.fields.get("transaction_id")
    for i, row in enumerate(rows, start=1):
        try:
            good.append(map_row(cfg, row))
        except (ValidationError, ValueError) as e:
            msgs = (
                [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]
                if isinstance(e, ValidationError) else [str(e)]
            )
            bad.append(RowError(row_number=i, source_id=row.get(id_col), errors=msgs))
    return MappingResult(mapping_version=cfg.version, transactions=good, rejected=bad)

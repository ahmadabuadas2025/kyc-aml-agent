"""Second synthetic bank, "Gulf Bank", stored in a SQL table with DIFFERENT
column names and codes than Demo Bank. The mapping agent has to figure them out.

Run:  python scripts/make_gulf_bank_db.py                      (SQLite file)
      python scripts/make_gulf_bank_db.py postgresql+psycopg://kyc:kyc@localhost:5432/kyc
"""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, text

random.seed(11)
ROOT = Path(__file__).resolve().parents[1]
url = sys.argv[1] if len(sys.argv) > 1 else f"sqlite:///{ROOT / 'data/synthetic/gulf_bank.db'}"

rows = []
start = datetime(2026, 11, 2, 8, 30)
for i in range(1, 16):
    wire = i % 4 == 0
    rows.append({
        "reference_no": f"GB-{7000 + i}",
        "iban": random.choice(["AE07GULF0000000001", "AE07GULF0000000002"]),
        "value_date": (start + timedelta(hours=11 * i)).strftime("%Y-%m-%dT%H:%M:%S"),
        "amount_aed": f"{random.uniform(100, 30000):.2f}",
        "ccy_code": "AED",
        "dc_flag": random.choice(["DEBIT", "CREDIT"]),
        "pay_method": "SWIFT" if wire else random.choice(["CARD", "CASH-DEP", "IBFT"]),
        "from_cntry": "AE",
        "to_cntry": random.choice(["IN", "PK", "TR", "AE"]) if wire else "AE",
        "remarks": "family support" if wire else "retail",
        "beneficiary": "Synthetic Person " + str(i) if wire else None,
        "swift_bic": "SYNTINBBXXX" if wire else None,
        "merchant": None if wire else "Synthetic Mall",
        "relationship_mgr": random.choice(["RM12", "RM07"]),
    })

engine = create_engine(url)
cols = list(rows[0])
with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS gulf_txn"))
    conn.execute(text(f"CREATE TABLE gulf_txn ({', '.join(c + ' TEXT' for c in cols)})"))
    conn.execute(
        text(f"INSERT INTO gulf_txn ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"),
        rows,
    )
print(f"wrote {len(rows)} rows to table gulf_txn at {engine.url.render_as_string(hide_password=True)}")

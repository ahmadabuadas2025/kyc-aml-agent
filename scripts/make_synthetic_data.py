"""Generate a synthetic bank export in "Demo Bank" format. No real people or data.

Run: python scripts/make_synthetic_data.py
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(7)
OUT = Path(__file__).resolve().parents[1] / "data" / "synthetic" / "demo_bank_transactions.csv"
COLS = ["TXN_REF", "ACCT_NO", "POST_DT", "AMT", "CCY", "DR_CR", "TXN_TYPE", "CTRY_FROM",
        "CTRY_TO", "NARRATIVE", "BENE_NAME", "BENE_BIC", "MERCH_NM", "MCC", "BRANCH_CD"]
start = datetime(2026, 11, 1, 9, 0)


def row(i, **kw):
    base = {
        "TXN_REF": f"DB{i:05d}", "ACCT_NO": random.choice(["ACC-001", "ACC-002", "ACC-003"]),
        "POST_DT": (start + timedelta(hours=7 * i)).strftime("%d/%m/%Y %H:%M"),
        "AMT": f"{random.uniform(20, 900):.2f}", "CCY": "USD", "DR_CR": "D",
        "TXN_TYPE": "POS", "CTRY_FROM": "US", "CTRY_TO": "US", "NARRATIVE": "card purchase",
        "BENE_NAME": "", "BENE_BIC": "", "MERCH_NM": random.choice(["Grocer", "Fuel Co", "Cafe"]),
        "MCC": random.choice(["5411", "5541", "5814"]), "BRANCH_CD": random.choice(["NY1", "NJ2"]),
    }
    base.update(kw)
    return base


rows = [row(i) for i in range(1, 21)]
# Structuring pattern: several cash deposits just under 10,000
rows += [row(20 + k, ACCT_NO="ACC-002", TXN_TYPE="CSH", DR_CR="C", AMT=f"{9400 + 150 * k:.2f}",
             NARRATIVE="cash deposit", MERCH_NM="", MCC="") for k in range(1, 4)]
# Large outbound cross-border wire to a trading company, vague purpose
rows.append(row(30, ACCT_NO="ACC-003", TXN_TYPE="SWT", AMT="48000.00", CTRY_TO="AE",
                NARRATIVE="consulting fee", BENE_NAME="Falcon Trading FZE", BENE_BIC="FALCAEADXXX",
                MERCH_NM="", MCC=""))
# Two deliberately bad rows, so you can see rejection reporting
rows.append(row(31, CCY="XXX"))            # unknown currency
rows.append(row(32, TXN_TYPE="CRYPTO"))     # bank code with no standard mapping

OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    w.writerows(rows)
print(f"wrote {len(rows)} rows to {OUT}")

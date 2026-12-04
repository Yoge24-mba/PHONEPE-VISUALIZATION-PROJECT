"""Step 1 of the project: clean + validate the raw PhonePe CSVs.

Run:  python preprocess.py
Reads  data/*.csv                (raw)
Writes data/cleaned/*.csv        (cleaned)
       data/cleaned/preprocessing_report.json
"""
import json
from pathlib import Path

import pandas as pd

from data_loader import RENAMES, STATE_COORDS, load_table

RAW, OUT = Path("data"), Path("data/cleaned")


def preprocess(raw_dir=RAW, out_dir=OUT, verbose=True) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report, cleaned = {}, {}
    for name in RENAMES:
        raw = pd.read_csv(Path(raw_dir) / f"{name}.csv")
        df = load_table(raw_dir, name)                      # rename, clean text, dtypes, dedupe, keys
        num = [c for c in ("Transaction Count", "Amount", "User Count", "Registered Users", "Percentage") if c in df]
        issues = []
        if (df[num] < 0).any().any():
            issues.append("negative values found")
        if df.Year.min() < 2018 or df.Quarter.isin([1, 2, 3, 4]).all() is False:
            issues.append("unexpected year/quarter")
        unknown = set(df.State) - set(STATE_COORDS)
        if unknown:
            issues.append(f"unknown states: {sorted(unknown)}")
        report[name] = {
            "raw_rows": len(raw), "clean_rows": len(df),
            "raw_nulls": int(raw.isna().sum().sum()),
            "raw_duplicates": int(raw.drop(columns=raw.columns[0]).duplicated().sum()),
            "index_column_removed": raw.columns[0].startswith("Unnamed"),
            "states": df.State.nunique(), "years": f"{df.Year.min()}-{df.Year.max()}",
            "periods": df.PeriodKey.nunique(), "issues": issues or ["none"],
        }
        df.to_csv(out_dir / f"{name}.csv", index=False)
        cleaned[name] = df
    # cross-table checks
    at, mt = cleaned["aggregated_transaction"], cleaned["map_transaction"]
    diff = abs(at.Amount.sum() - mt.Amount.sum()) / at.Amount.sum()
    report["_reconciliation"] = {
        "aggregated_vs_map_amount_diff_pct": round(float(diff) * 100, 6),
        "states_match_map_user": set(cleaned["map_user"].State) == set(at.State),
        "periods_complete": at.PeriodKey.nunique() == 20,
    }
    (out_dir / "preprocessing_report.json").write_text(json.dumps(report, indent=2))
    if verbose:
        print(f"{'table':26}{'raw':>8}{'clean':>8}{'nulls':>7}{'dups':>6}")
        for n, r in report.items():
            if not n.startswith("_"):
                print(f"{n:26}{r['raw_rows']:>8}{r['clean_rows']:>8}{r['raw_nulls']:>7}{r['raw_duplicates']:>6}  {r['issues']}")
        print("reconciliation:", report["_reconciliation"])
    return report


if __name__ == "__main__":
    preprocess()

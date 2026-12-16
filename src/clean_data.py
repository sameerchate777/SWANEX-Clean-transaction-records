"""Clean retail transaction records (SWYNEX Data Analyst Internship, Task 1).

Usage: python src/clean_data.py [input_csv] [output_dir]
Raw input is never modified. Outputs: clean CSV, quarantine CSV, quality log.
"""
import sys, json
from pathlib import Path
import pandas as pd

CATEGORIES = {"electronics", "home", "accessories", "office"}

def clean(df_raw: pd.DataFrame):
    """Return (accepted, duplicates, quarantined, log_dict)."""
    required = ["order_id","date","region","category","quantity","unit_price","unit_cost","returned"]
    missing_cols = [c for c in required if c not in df_raw.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    df = df_raw.copy()
    df["source_row"] = df.index + 2            # row number in raw file (header = row 1)
    n_in = len(df)
    if n_in == 0:
        empty = df.assign(quarantine_reason=pd.Series(dtype=str))
        return df, df, empty, {"rows_in": 0, "exact_duplicates_removed": 0, "quarantined": 0, "accepted": 0}

    # Step 1: exact duplicate removal (keep first). Compare raw columns only.
    dup_mask = df.duplicated(subset=required, keep="first")
    dups = df[dup_mask].copy()
    df = df[~dup_mask].copy()

    # Step 2: strict parsing + trimming
    df["category"] = df["category"].str.strip().str.title()
    df["region"] = df["region"].str.strip().str.title()
    df["date_parsed"] = pd.to_datetime(df["date"].str.strip(), format="%Y-%m-%d", errors="coerce")
    df["unit_price_n"] = pd.to_numeric(df["unit_price"].str.strip(), errors="coerce")
    df["quantity_n"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["unit_cost_n"] = pd.to_numeric(df["unit_cost"], errors="coerce")
    df["returned_n"] = pd.to_numeric(df["returned"], errors="coerce")

    reasons = []
    for _, r in df.iterrows():
        rs = []
        if pd.isna(r.date_parsed): rs.append("invalid_date")
        if pd.isna(r.unit_price_n): rs.append("missing_unit_price")
        elif r.unit_price_n <= 0: rs.append("non_positive_unit_price")
        if pd.isna(r.quantity_n) or r.quantity_n <= 0: rs.append("invalid_quantity")
        if pd.isna(r.unit_cost_n) or r.unit_cost_n < 0: rs.append("invalid_unit_cost")
        if r.returned_n not in (0, 1): rs.append("invalid_returned_flag")
        if r.category.lower() not in CATEGORIES: rs.append("unknown_category")
        reasons.append(";".join(rs))
    df["quarantine_reason"] = reasons

    quarantined = df[df.quarantine_reason != ""].copy()
    ok = df[df.quarantine_reason == ""].copy()

    out = pd.DataFrame({
        "order_id": ok.order_id,
        "date": ok.date_parsed.dt.strftime("%Y-%m-%d"),
        "region": ok.region,
        "category": ok.category,
        "quantity": ok.quantity_n.astype(int),
        "unit_price": ok.unit_price_n,
        "unit_cost": ok.unit_cost_n,
        "returned": ok.returned_n.astype(int),
    })
    out["revenue"] = out.quantity * out.unit_price
    out["profit"] = (out.revenue - out.quantity * out.unit_cost).round(2)
    # Revenue/profit counted only for non-returned orders (returned rows kept, value 0 in net columns)
    out["net_revenue"] = out.revenue.where(out.returned == 0, 0.0)
    out["net_profit"] = out.profit.where(out.returned == 0, 0.0)

    quarantined_out = quarantined[["source_row"] + required + ["quarantine_reason"]]
    dups_out = dups[["source_row"] + required]
    log = {
        "rows_in": n_in,
        "exact_duplicates_removed": int(len(dups)),
        "quarantined": int(len(quarantined)),
        "accepted": int(len(out)),
        "quarantine_breakdown": quarantined.quarantine_reason.value_counts().to_dict(),
        "category_labels_trimmed": int((df_raw.category != df_raw.category.str.strip()).sum()),
        "duplicate_order_ids_with_conflicting_content": int(
            df_raw.drop_duplicates().order_id.duplicated().sum()),
        "unique_order_ids_accepted": int(out.order_id.nunique()),
        "net_revenue_non_returned": round(float(out.net_revenue.sum()), 2),
        "net_profit_non_returned": round(float(out.net_profit.sum()), 2),
        "returned_rows_accepted": int((out.returned == 1).sum()),
    }
    assert log["rows_in"] == log["exact_duplicates_removed"] + log["quarantined"] + log["accepted"], "reconciliation failed"
    return out, dups_out, quarantined_out, log

def main(inp="data/raw/retail-sales-raw.csv", outdir="data/cleaned"):
    out_dir = Path(outdir); out_dir.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(inp, dtype=str, keep_default_na=False)
    out, dups, quar, log = clean(raw)
    out.to_csv(out_dir/"retail-sales-clean.csv", index=False)
    quar.to_csv(out_dir/"quarantined-rows.csv", index=False)
    dups.to_csv(out_dir/"removed-duplicates.csv", index=False)
    (out_dir/"quality-log.json").write_text(json.dumps(log, indent=2))
    lines = ["# Quality log", "", "| Metric | Value |", "|---|---|"]
    for k, v in log.items(): lines.append(f"| {k} | {v} |")
    (out_dir/"quality-log.md").write_text("\n".join(lines) + "\n")
    print(json.dumps(log, indent=2))

if __name__ == "__main__":
    main(*sys.argv[1:3])

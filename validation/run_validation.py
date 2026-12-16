"""Runs validation cases and writes validation/validation-results.csv (template format)."""
import sys, io, csv
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import pandas as pd
from clean_data import clean

RAW = Path(__file__).resolve().parent.parent / "data/raw/retail-sales-raw.csv"
CLEAN = Path(__file__).resolve().parent.parent / "data/cleaned/retail-sales-clean.csv"
rows = []
def rec(i, case, exp, obs, ok, ev): rows.append([i, case, exp, obs, "PASS" if ok else "FAIL", ev])

raw = pd.read_csv(RAW, dtype=str, keep_default_na=False)

# T01 normal input
out, dups, quar, log = clean(raw)
ok = (log["rows_in"] == 525 and log["exact_duplicates_removed"] == 25 and log["quarantined"] == 17
      and log["accepted"] == 483 and 525 == 25 + 17 + 483)
rec("T01", "Normal input", "525 in = 25 duplicates + 17 quarantined + 483 accepted; no duplicate order_id, no invalid dates or missing prices in clean file",
    f"in={log['rows_in']}, dups={log['exact_duplicates_removed']}, quarantined={log['quarantined']}, accepted={log['accepted']}",
    ok, "quality-log.json; removed-duplicates.csv; quarantined-rows.csv")
c = pd.read_csv(CLEAN, dtype={"order_id": str})
ok2 = (c.order_id.is_unique and c.unit_price.notna().all()
       and pd.to_datetime(c.date, format="%Y-%m-%d", errors="coerce").notna().all()
       and c.category.isin(["Electronics","Home","Accessories","Office"]).all())
rec("T01b", "Normal input: clean file integrity", "order_id unique; unit_price complete; all dates valid ISO; 4 trimmed categories only",
    f"unique_ids={c.order_id.is_unique}, null_prices={int(c.unit_price.isna().sum())}, categories={sorted(c.category.unique())}",
    ok2, "retail-sales-clean.csv checked with pandas")

# T02 empty input (header only)
empty = raw.iloc[0:0]
try:
    o, d, q, l = clean(empty)
    ok = l["rows_in"] == 0 and l["accepted"] == 0
    obs = f"no crash; accepted={l['accepted']}, quarantined={l['quarantined']}"
except Exception as e:
    ok, obs = False, f"crashed: {e}"
rec("T02", "Missing or empty input", "Header-only file handled without crash; 0 rows accepted", obs, ok, "clean(empty DataFrame) in run_validation.py")
try:
    clean(raw.drop(columns=["unit_price"])); ok, obs = False, "no error raised"
except ValueError as e:
    ok, obs = True, f"ValueError: {e}"
rec("T02b", "Missing required column", "Clear error naming missing column 'unit_price'", obs, ok, "clean(raw without unit_price)")

# T03 constraint violation
bad = pd.DataFrame([
    ["ORD-X1","2026-02-30","North","Home","2","100","50","0"],   # impossible date
    ["ORD-X2","2026-03-01","North","Home","2","","50","0"],      # missing price
    ["ORD-X3","2026-03-01","North","Home","-3","100","50","0"],  # negative qty
    ["ORD-X4","2026-03-01","North","Home","2","-100","50","0"],  # negative price
    ["ORD-X5","2026-03-01","North","Toys","2","100","50","0"],   # unknown category
    ["ORD-X6","2026-03-01","North","Home","2","100","50","1"],   # valid control row
], columns=raw.columns)
o, d, q, l = clean(bad)
ok = len(q) == 5 and list(o.order_id) == ["ORD-X6"]
rec("T03", "Constraint violation", "5 bad rows (impossible date, missing price, negative qty, negative price, unknown category) quarantined; 1 valid row accepted",
    f"quarantined={len(q)} reasons={list(q.quarantine_reason)}; accepted={list(o.order_id)}", ok, "synthetic 6-row test frame in run_validation.py")

# T04 same-amount distinct transactions kept; keep-first duplicate rule
t = pd.DataFrame([
    ["ORD-A","2026-01-01","East","Home","1","100","50","0"],
    ["ORD-A","2026-01-01","East","Home","1","100","50","0"],   # exact dup
    ["ORD-B","2026-01-01","East","Home","1","100","50","0"],   # same amounts, different id
], columns=raw.columns)
o, d, q, l = clean(t)
rec("T04", "Duplicate rule", "Exact duplicate removed (keep first); distinct order with same amounts kept", f"accepted={list(o.order_id)}, removed_source_rows={list(d.source_row)}",
    list(o.order_id) == ["ORD-A","ORD-B"] and list(d.source_row) == [3], "synthetic 3-row test frame")

# T05 reconciliation of revenue
ok = abs(c.net_revenue.sum() - (c.quantity * c.unit_price)[c.returned == 0].sum()) < 0.01
rec("T05", "Revenue calculation", "net_revenue = sum(quantity x unit_price) over non-returned accepted rows", f"net_revenue={c.net_revenue.sum():.2f}", ok, "recomputed independently from clean CSV")

with open(Path(__file__).parent / "validation-results.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["test_id","test_case","expected","observed","pass_fail","evidence"]); w.writerows(rows)
for r in rows: print(r[0], r[4], "-", r[3])

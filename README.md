# Task 1: Clean Transaction Records (SWYNEX Data Analyst Internship)

Simulated retail profitability project. All data is **synthetic** practice data supplied by SWYNEX (`retail-sales-raw.csv`). No credentials or personal data are included.

## Deliverables
| File | Purpose |
|---|---|
| `data/raw/retail-sales-raw.csv` | Original input, **never modified** (525 rows, 8 fields) |
| `data/cleaned/retail-sales-clean.csv` | Clean output (483 rows) |
| `data/cleaned/quarantined-rows.csv` | 17 rows set aside, with reason and raw source row number |
| `data/cleaned/removed-duplicates.csv` | 25 exact duplicate rows removed |
| `data/cleaned/quality-log.md` / `.json` | Quality log with counts and reconciliation |
| `validation/validation-results.csv` | Validation cases (expected / observed / pass_fail / evidence) |
| `src/clean_data.py`, `validation/run_validation.py` | Workflow code |

## Workflow (original -> output)
`raw CSV` -> read everything as text -> **1.** remove exact duplicates (keep first) -> **2.** trim/normalise category and region labels -> **3.** strict date parsing (`YYYY-MM-DD`) and numeric parsing -> **4.** quarantine rows violating constraints -> **5.** add `revenue`, `profit`, `net_revenue`, `net_profit` -> clean CSV + logs.

## How to reproduce
```
pip install -r requirements.txt
python src/clean_data.py                 # writes data/cleaned/*
python validation/run_validation.py      # writes validation/validation-results.csv
```
Tested with Python 3 and pandas.

## Findings
| Check | Result |
|---|---|
| Rows in | 525 |
| Exact duplicate rows removed (keep first) | 25 (all duplicate order IDs were exact copies; 0 IDs with conflicting content) |
| Invalid dates (`invalid-date`) | 10 rows quarantined (after deduplication; 12 in raw incl. duplicates) |
| Missing `unit_price` | 8 rows quarantined (10 in raw incl. duplicates); 1 row had both problems |
| Category labels with trailing spaces / lowercase (`home `, `office `...) | 9 fixed by trimming and title-casing |
| **Accepted** | **483** |
| Reconciliation | 525 = 25 duplicates + 17 quarantined + 483 accepted |
| Net revenue (non-returned, accepted) | 699,180.00 |
| Net profit (non-returned, accepted) | 244,662.88 |

Quarantine breakdown: 9 invalid_date, 7 missing_unit_price, 1 both (17 total).

## Assumptions and decisions
1. **Duplicates:** only rows identical in all 8 fields are removed; the first copy is kept. Distinct transactions with equal amounts are kept (tested in T04).
2. **Invalid dates:** values not matching `YYYY-MM-DD` as a real calendar date are quarantined, not guessed.
3. **Missing unit_price:** not imputed. Although price tiers repeat (80/120/250/450/900), guessing would invent revenue, so these rows are quarantined for source follow-up.
4. **Order of operations:** duplicates are removed first, so a duplicated bad row is counted once in quarantine.
5. **Categories/regions:** trimmed and title-cased (`home ` -> `Home`). Values outside the four known categories would be quarantined (none found).
6. **Returned orders:** kept in the clean file (`returned = 1`, 39 rows) but contribute 0 to `net_revenue` / `net_profit`. `revenue` and `profit` still show gross values.
7. `revenue = quantity x unit_price`; `profit = revenue - quantity x unit_cost`.
8. `order_id` is handled as text.

## Limitations
- Quarantined rows are excluded, so totals understate true sales (about 3% of unique rows).
- No source system exists to recover missing prices or dates.
- `unit_cost` was not range-checked beyond being numeric and non-negative.
- Data dictionary says date may be "ISO date/time"; all valid dates in the file are date-only.

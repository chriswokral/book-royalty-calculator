# book-royalty-calculator

Small Python 3 demo that turns **contract terms** plus **period sales** into author/publisher royalty statements for print, ebook, and audiobook formats. Uses only the Python standard library, `decimal.Decimal` with **ROUND_HALF_UP** to the cent, and synthetic fictional data.

Author: Chris Wokral

## What it does

- Validates `sales.csv` and writes `validation_report.txt` (missing columns, unknown title/format, negative units, net receipts above list caps **in row currency**, missing or non-positive FX rates, duplicate rows). Validation failures stop the run with a clear stderr message.
- Optional **multi-currency** sales: configure `fx_rates` and per-period `fx_rates_by_period` in `contract_terms.json`; royalties convert into `statement_currency` with a single rounding step per line (`basis × rate% × fx_rate`, then half-up to the cent).
- Calculates royalties per title/format/**rate band** line (print escalators, high-discount net rates, net-receipt ebook/audio rates).
- Applies **print reserves** (hold + configured release), **advance recoupment**, and optional **author splits** with cent rounding that always sums exactly.
- Writes `royalty_statement.csv` (including `currency` and `fx_rate` per line) and `royalty_summary.txt` (FX table when foreign currencies appear).

## Quick start

```bash
python3 book_royalty.py \
  --terms samples/contract_terms.json \
  --sales samples/sales.csv \
  --out samples/
```

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

## Worked example (hand-checked)

Sample data covers title **T100** (*Lanterns Over Mill Harbor*), co-authors **60/40**, prior hardcover units **4,500**, advance opening **$3,000.00**, a **$400.00** reserve release in 2026-Q2, and FX defaults **GBP→USD 1.27**, **EUR→USD 1.08** with **GBP 1.30** in 2026-Q2.

### USD lines (T100)

| Component | Arithmetic | Amount (USD) |
|-----------|------------|--------------|
| Print Q1 tier-1 (500 × $28 × 10%) | band fill to 5,000 units | 1,400.00 |
| Print Q1 tier-2 (300 × $28 × 12.5%) | remainder of 800-unit row | 1,050.00 |
| Print Q1 high discount (7.5% × $1,960 net) | 75% discount row | 147.00 |
| Ebook Q1 (25% × $7,492.50 net) | net receipts basis | 1,873.13 |
| Audiobook Q1 (20% × $4,197.90 net) | net receipts basis | 839.58 |
| Print Q2 (580 × $28 × 12.5%) | after 5,500 cumulative units | 2,030.00 |

### Foreign-currency lines (converted to USD)

| Row | Royalty in source currency | FX | Statement (USD) |
|-----|------------------------------|-----|-----------------|
| T100 ebook Q2 (GBP) | 25% × £599.25 net = £149.8125 | 1.30 (Q2 override) | round(149.8125 × 1.30) = **194.76** |
| T200 paperback Q2 (EUR) | 12% × €2,320.00 net = €278.40 | 1.08 | round(278.40 × 1.08) = **300.67** |

### T100 totals

| Step | Arithmetic | Amount (USD) |
|------|------------|--------------|
| **Gross earned** | USD lines + GBP line | **7,534.47** |
| Reserve held (25% on print gross only) | 4,627.00 × 25% | 1,156.75 |
| Reserve released | configured liquidation | 400.00 |
| Net after reserve | 7,534.47 − 1,156.75 + 400.00 | 6,777.72 |
| Advance recouped | opening 3,000.00 | 3,000.00 |
| **Payable (title)** | 6,777.72 − 3,000.00 | **3,777.72** |
| Jordan Ellis (60%) | split rounding | 2,266.63 |
| Riley Quinn (40%) | remainder cent | 1,511.09 |

### T200 totals (includes EUR row)

| Step | Amount (USD) |
|------|--------------|
| Gross (768.00 USD + 300.67 EUR→USD) | 1,068.67 |
| Reserve held (20% on print) | 213.73 |
| **Payable** | **854.94** |

The same figures are asserted in `tests/test_integration.py::test_sample_payable_hand_check` and `tests/test_fx.py`.

Contracts without `fx_rates` remain valid when every sales row uses `statement_currency` (rate 1).

## How correctness is checked

- **29** `unittest` cases cover validation failures, FX defaults and per-period overrides, missing/invalid FX errors, escalator band crossing, high-discount net rates, reserve hold/release, partial and full advance recoupment, multi-currency statement totals, split rounding, CLI behavior, backward compatibility, and the full sample bundle.
- Worked-example arithmetic is spelled out in test comments/docstrings and mirrored in the table above.
- Money helpers always reconcile split pennies to the source total.

## Project layout

- `book_royalty.py` — CLI entry point
- `royalty/` — validation, FX helpers, calculation, output helpers
- `samples/` — fictional contract, sales, and generated statements
- `tests/` — unit and integration tests

## License

MIT — see [LICENSE](LICENSE).
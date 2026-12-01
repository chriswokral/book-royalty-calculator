# book-royalty-calculator

Small Python 3 demo that turns **contract terms** plus **period sales** into author/publisher royalty statements for print, ebook, and audiobook formats. Uses only the Python standard library, `decimal.Decimal` with **ROUND_HALF_UP** to the cent, and synthetic fictional data.

Author: Chris Wokral

## What it does

- Validates `sales.csv` and writes `validation_report.txt` (missing columns, unknown title/format, negative units, net receipts above list caps, duplicate rows). Validation failures stop the run with a clear stderr message.
- Calculates royalties per title/format/**rate band** line (print escalators, high-discount net rates, net-receipt ebook/audio rates).
- Applies **print reserves** (hold + configured release), **advance recoupment**, and optional **author splits** with cent rounding that always sums exactly.
- Writes `royalty_statement.csv` and `royalty_summary.txt`.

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

Sample data covers title **T100** (*Lanterns Over Mill Harbor*), co-authors **60/40**, prior hardcover units **4,500**, advance opening **$3,000.00**, and a **$400.00** reserve release in 2026-Q2.

| Component | Arithmetic | Amount (USD) |
|-----------|------------|--------------|
| Print Q1 tier-1 (500 × $28 × 10%) | band fill to 5,000 units | 1,400.00 |
| Print Q1 tier-2 (300 × $28 × 12.5%) | remainder of 800-unit row | 1,050.00 |
| Print Q1 high discount (7.5% × $1,960 net) | 75% discount row | 147.00 |
| Ebook Q1 (25% × $7,492.50 net) | net receipts basis | 1,873.13 |
| Audiobook Q1 (20% × $4,197.90 net) | net receipts basis | 839.58 |
| Print Q2 (580 × $28 × 12.5%) | after 5,500 cumulative units | 2,030.00 |
| **Gross earned** | sum of lines | **7,339.71** |
| Reserve held (25% on print gross) | print only | 1,156.75 |
| Reserve released | configured liquidation | 400.00 |
| Net after reserve | 7,339.71 − 1,156.75 + 400.00 | 6,582.96 |
| Advance recouped | opening 3,000.00 | 3,000.00 |
| **Payable (title)** | 6,582.96 − 3,000.00 | **3,582.96** |
| Jordan Ellis (60%) | split rounding | 2,149.78 |
| Riley Quinn (40%) | remainder cent | 1,433.18 |

The same figures are asserted in `tests/test_integration.py::test_sample_payable_hand_check`.

## How correctness is checked

- **18** `unittest` cases cover validation failures, escalator band crossing, high-discount net rates, reserve hold/release, partial and full advance recoupment, split rounding, CLI behavior, and the full sample bundle.
- Worked-example arithmetic is spelled out in test comments/docstrings and mirrored in the table above.
- Money helpers always reconcile split pennies to the source total.

## Project layout

- `book_royalty.py` — CLI entry point
- `royalty/` — validation, calculation, output helpers
- `samples/` — fictional contract, sales, and generated statements
- `tests/` — unit and integration tests

## License

MIT — see [LICENSE](LICENSE).
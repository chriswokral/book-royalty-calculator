import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path

from royalty.calculator import compute_statements, load_terms
from royalty.validation import validate_sales


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"


class IntegrationTests(unittest.TestCase):
    def test_sample_bundle_validation_passes(self):
        terms = load_terms(SAMPLES / "contract_terms.json")
        known_titles = set(terms["titles"])
        known_formats = {k: set(v["formats"]) for k, v in terms["titles"].items()}
        with (SAMPLES / "sales.csv").open(newline="", encoding="utf-8") as fh:
            import csv

            reader = csv.DictReader(fh)
            rows = list(reader)
            fields = reader.fieldnames
        issues, normalized = validate_sales(rows, fields, known_titles, known_formats)
        self.assertEqual(issues, [])
        self.assertGreater(len(normalized), 0)

    def test_sample_payable_hand_check(self):
        terms = load_terms(SAMPLES / "contract_terms.json")
        with (SAMPLES / "sales.csv").open(newline="", encoding="utf-8") as fh:
            import csv

            reader = csv.DictReader(fh)
            rows = list(reader)
            fields = reader.fieldnames
        _, sales = validate_sales(
            rows,
            fields,
            set(terms["titles"]),
            {k: set(v["formats"]) for k, v in terms["titles"].items()},
        )
        _, ledgers, authors = compute_statements(terms, sales)
        # T100 payable before split should be $3,582.96 (see README worked example)
        self.assertEqual(ledgers["T100"].payable_before_split, Decimal("3582.96"))
        self.assertEqual(authors["AUTH-01"]["payable"], Decimal("2149.78"))
        self.assertEqual(authors["AUTH-02"]["payable"], Decimal("1433.18"))
        self.assertEqual(
            authors["AUTH-01"]["payable"] + authors["AUTH-02"]["payable"],
            Decimal("3582.96"),
        )

    def test_cli_generates_outputs(self):
        out = ROOT / "tests" / "_tmp_out"
        out.mkdir(exist_ok=True)
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "book_royalty.py"),
                "--terms",
                str(SAMPLES / "contract_terms.json"),
                "--sales",
                str(SAMPLES / "sales.csv"),
                "--out",
                str(out),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((out / "royalty_statement.csv").is_file())
        self.assertTrue((out / "royalty_summary.txt").is_file())
        self.assertTrue((out / "validation_report.txt").is_file())

    def test_cli_fails_on_bad_sales(self):
        bad = ROOT / "tests" / "bad_sales.csv"
        bad.write_text(
            "period,title_id,format,channel,units,returns,list_price,net_receipts,discount_pct,currency\n"
            "2026-Q1,UNKNOWN,ebook,Retail,1,0,10.00,5.00,0,USD\n",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "book_royalty.py"),
                "--terms",
                str(SAMPLES / "contract_terms.json"),
                "--sales",
                str(bad),
                "--out",
                str(ROOT / "tests" / "_tmp_bad"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("validation failed", proc.stderr.lower())


if __name__ == "__main__":
    unittest.main()
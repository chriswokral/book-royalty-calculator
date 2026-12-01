import unittest
from decimal import Decimal

from royalty.money import D
from royalty.validation import validate_sales


class ValidationTests(unittest.TestCase):
    def _terms_maps(self):
        titles = {"T1"}
        formats = {"T1": {"print_hardcover", "ebook"}}
        return titles, formats

    def test_unknown_title_and_format(self):
        titles, formats = self._terms_maps()
        rows = [
            {
                "period": "2026-Q1",
                "title_id": "BAD",
                "format": "ebook",
                "channel": "Retail",
                "units": "1",
                "returns": "0",
                "list_price": "10.00",
                "net_receipts": "7.00",
                "discount_pct": "0",
                "currency": "USD",
            }
        ]
        issues, _ = validate_sales(rows, list(rows[0].keys()), titles, formats)
        self.assertTrue(any("unknown title_id" in i for i in issues))

    def test_negative_units(self):
        titles, formats = self._terms_maps()
        rows = [
            {
                "period": "2026-Q1",
                "title_id": "T1",
                "format": "ebook",
                "channel": "Retail",
                "units": "-1",
                "returns": "0",
                "list_price": "10.00",
                "net_receipts": "7.00",
                "discount_pct": "0",
                "currency": "USD",
            }
        ]
        issues, _ = validate_sales(rows, list(rows[0].keys()), titles, formats)
        self.assertTrue(any("negative units" in i for i in issues))

    def test_net_receipts_exceeds_cap(self):
        titles, formats = self._terms_maps()
        rows = [
            {
                "period": "2026-Q1",
                "title_id": "T1",
                "format": "ebook",
                "channel": "Retail",
                "units": "2",
                "returns": "0",
                "list_price": "10.00",
                "net_receipts": "25.00",
                "discount_pct": "0",
                "currency": "USD",
            }
        ]
        issues, _ = validate_sales(rows, list(rows[0].keys()), titles, formats)
        self.assertTrue(any("exceeds list_price*units" in i for i in issues))

    def test_duplicate_rows(self):
        titles, formats = self._terms_maps()
        row = {
            "period": "2026-Q1",
            "title_id": "T1",
            "format": "ebook",
            "channel": "Retail",
            "units": "1",
            "returns": "0",
            "list_price": "10.00",
            "net_receipts": "7.00",
            "discount_pct": "0",
            "currency": "USD",
        }
        issues, _ = validate_sales([row, row], list(row.keys()), titles, formats)
        self.assertTrue(any("Duplicate row" in i for i in issues))

    def test_missing_column(self):
        titles, formats = self._terms_maps()
        rows = [{"period": "2026-Q1", "title_id": "T1"}]
        issues, _ = validate_sales(rows, ["period", "title_id"], titles, formats)
        self.assertTrue(any("Missing required column" in i for i in issues))


if __name__ == "__main__":
    unittest.main()
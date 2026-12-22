import unittest
from decimal import Decimal

from royalty.calculator import compute_statements, royalty_for_sale_row
from royalty.fx import resolve_fx_rate
from royalty.money import D
from royalty.validation import validate_sales


class FxRateResolutionTests(unittest.TestCase):
    def test_statement_currency_defaults_to_one(self):
        terms = {"statement_currency": "USD", "fx_rates": {"GBP": "1.27"}}
        self.assertEqual(resolve_fx_rate(terms, "2026-Q1", "USD"), D(1))

    def test_default_fx_rate(self):
        terms = {"statement_currency": "USD", "fx_rates": {"GBP": "1.27"}}
        self.assertEqual(resolve_fx_rate(terms, "2026-Q1", "GBP"), D("1.27"))

    def test_period_override(self):
        terms = {
            "statement_currency": "USD",
            "fx_rates": {"GBP": "1.27"},
            "fx_rates_by_period": {"2026-Q2": {"GBP": "1.30"}},
        }
        self.assertEqual(resolve_fx_rate(terms, "2026-Q1", "GBP"), D("1.27"))
        self.assertEqual(resolve_fx_rate(terms, "2026-Q2", "GBP"), D("1.30"))

    def test_missing_rate_returns_none(self):
        terms = {"statement_currency": "USD"}
        self.assertIsNone(resolve_fx_rate(terms, "2026-Q1", "GBP"))

    def test_non_positive_rate_returns_none(self):
        terms = {"statement_currency": "USD", "fx_rates": {"GBP": "0"}}
        self.assertIsNone(resolve_fx_rate(terms, "2026-Q1", "GBP"))
        terms["fx_rates"]["GBP"] = "-1.5"
        self.assertIsNone(resolve_fx_rate(terms, "2026-Q1", "GBP"))


class FxValidationTests(unittest.TestCase):
    def _base_row(self, currency="USD", period="2026-Q1"):
        return {
            "period": period,
            "title_id": "T1",
            "format": "ebook",
            "channel": "Retail",
            "units": "10",
            "returns": "0",
            "list_price": "9.99",
            "net_receipts": "99.90",
            "discount_pct": "0",
            "currency": currency,
        }

    def test_missing_fx_fails_with_line_number(self):
        titles = {"T1"}
        formats = {"T1": {"ebook"}}
        terms = {"statement_currency": "USD"}
        row = self._base_row(currency="GBP")
        issues, _ = validate_sales(
            [row], list(row.keys()), titles, formats, terms
        )
        self.assertTrue(any("Line 2:" in i and "FX rate" in i for i in issues))

    def test_foreign_currency_with_rate_passes(self):
        titles = {"T1"}
        formats = {"T1": {"ebook"}}
        terms = {"statement_currency": "USD", "fx_rates": {"GBP": "1.27"}}
        row = self._base_row(currency="GBP")
        issues, norm = validate_sales(
            [row], list(row.keys()), titles, formats, terms
        )
        self.assertEqual(issues, [])
        self.assertEqual(norm[0]["currency"], "GBP")

    def test_list_cap_still_in_row_currency(self):
        titles = {"T1"}
        formats = {"T1": {"ebook"}}
        terms = {"statement_currency": "USD", "fx_rates": {"GBP": "1.27"}}
        row = self._base_row(currency="GBP")
        row["units"] = "2"
        row["list_price"] = "10.00"
        row["net_receipts"] = "25.00"
        issues, _ = validate_sales(
            [row], list(row.keys()), titles, formats, terms
        )
        self.assertTrue(any("exceeds list_price*units" in i for i in issues))


class FxCalculationTests(unittest.TestCase):
    def test_single_rounding_net_basis(self):
        # 599.25 * 25% = 149.8125 GBP; * 1.30 = 194.75625 -> 194.76
        fmt_cfg = {"rate_basis": "net", "rate_pct": 25}
        title_cfg = {"title_name": "Test"}
        terms = {
            "statement_currency": "USD",
            "fx_rates": {"GBP": "1.27"},
            "fx_rates_by_period": {"2026-Q2": {"GBP": "1.30"}},
        }
        row = {
            "period": "2026-Q2",
            "title_id": "T",
            "format": "ebook",
            "units": 100,
            "returns": 0,
            "list_price": D("7.99"),
            "net_receipts": D("599.25"),
            "discount_pct": D("0"),
            "currency": "GBP",
        }
        lines = []
        gross = royalty_for_sale_row(row, title_cfg, fmt_cfg, {}, lines, terms)
        self.assertEqual(gross, Decimal("194.76"))
        self.assertEqual(lines[0].currency, "GBP")
        self.assertEqual(lines[0].fx_rate, D("1.30"))

    def test_eur_print_conversion_in_statement(self):
        terms = {
            "statement_currency": "USD",
            "fx_rates": {"EUR": "1.08"},
            "titles": {
                "T1": {
                    "title_name": "Foreign Print",
                    "authors": [{"id": "A1", "name": "Author", "split_pct": 100}],
                    "advance_opening_balance_usd": "0",
                    "formats": {
                        "print_paperback": {
                            "rate_basis": "net",
                            "rate_pct": 12,
                            "reserve_pct": 20,
                        }
                    },
                }
            },
            "reserve_releases": {},
        }
        sales = [
            {
                "period": "2026-Q2",
                "title_id": "T1",
                "format": "print_paperback",
                "channel": "Retail",
                "units": 200,
                "returns": 0,
                "list_price": D("14.50"),
                "net_receipts": D("2320.00"),
                "discount_pct": D("0"),
                "currency": "EUR",
                "line_no": 2,
            }
        ]
        # 2320 * 12% = 278.40 EUR * 1.08 = 300.672 -> 300.67 gross
        # reserve 20% = 60.13
        # payable = 300.67 - 60.13 = 240.54
        _, ledgers, authors = compute_statements(terms, sales)
        self.assertEqual(ledgers["T1"].gross_royalty, Decimal("300.67"))
        self.assertEqual(ledgers["T1"].reserve_held, Decimal("60.13"))
        self.assertEqual(ledgers["T1"].payable_before_split, Decimal("240.54"))
        self.assertEqual(authors["A1"]["payable"], Decimal("240.54"))

    def test_backward_compat_no_fx_rates_all_usd(self):
        terms = {
            "titles": {
                "T1": {
                    "title_name": "Legacy",
                    "authors": [{"id": "A1", "name": "Writer", "split_pct": 100}],
                    "advance_opening_balance_usd": "0",
                    "formats": {"ebook": {"rate_basis": "net", "rate_pct": 25}},
                }
            },
            "reserve_releases": {},
        }
        row = {
            "period": "2026-Q1",
            "title_id": "T1",
            "format": "ebook",
            "channel": "Store",
            "units": "10",
            "returns": "0",
            "list_price": "10.00",
            "net_receipts": "100.00",
            "discount_pct": "0",
            "currency": "USD",
        }
        issues, norm = validate_sales(
            [row],
            list(row.keys()),
            {"T1"},
            {"T1": {"ebook"}},
            terms,
        )
        self.assertEqual(issues, [])
        _, ledgers, _ = compute_statements(terms, norm)
        self.assertEqual(ledgers["T1"].gross_royalty, Decimal("25.00"))


if __name__ == "__main__":
    unittest.main()
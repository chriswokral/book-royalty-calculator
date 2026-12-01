import unittest
from decimal import Decimal

from royalty.calculator import compute_statements, royalty_for_sale_row
from royalty.money import D


class RoyaltyLogicTests(unittest.TestCase):
    def test_high_discount_net_rate(self):
        # Net receipts $1,960.00 at 75% discount; reduced rate 7.5% on net
        # 1960 * 0.075 = $147.00
        fmt_cfg = {
            "rate_basis": "list",
            "escalators": [{"up_to_units": None, "rate_pct": 10}],
            "high_discount_threshold_pct": 55,
            "high_discount_rate_pct": 7.5,
        }
        title_cfg = {"title_name": "Test", "prior_units_sold": {}}
        row = {
            "period": "2026-Q1",
            "title_id": "T",
            "format": "print_hardcover",
            "units": 200,
            "returns": 0,
            "list_price": D("28.00"),
            "net_receipts": D("1960.00"),
            "discount_pct": D("75"),
        }
        lines = []
        gross = royalty_for_sale_row(row, title_cfg, fmt_cfg, {}, lines)
        self.assertEqual(gross, Decimal("147.00"))
        self.assertEqual(lines[0].rate_band, "high_discount")

    def test_reserve_and_release(self):
        terms = {
            "titles": {
                "T1": {
                    "title_name": "Sample",
                    "authors": [{"id": "A1", "name": "Writer", "split_pct": 100}],
                    "advance_opening_balance_usd": "0",
                    "formats": {
                        "print_hardcover": {
                            "rate_basis": "list",
                            "rate_pct": 10,
                            "reserve_pct": 25,
                            "reserve_periods": 2,
                        }
                    },
                }
            },
            "reserve_releases": {"T1": [{"amount_usd": "50.00"}]},
        }
        sales = [
            {
                "period": "2026-Q1",
                "title_id": "T1",
                "format": "print_hardcover",
                "channel": "Retail",
                "units": 10,
                "returns": 0,
                "list_price": D("20.00"),
                "net_receipts": D("200.00"),
                "discount_pct": D("0"),
                "currency": "USD",
                "line_no": 2,
            }
        ]
        # Gross 10 * 20 * 10% = $20.00; reserve 25% = $5.00 held; release $50
        # Payable = 20 - 5 + 50 = $65.00
        _, ledgers, authors = compute_statements(terms, sales)
        self.assertEqual(ledgers["T1"].gross_royalty, Decimal("20.00"))
        self.assertEqual(ledgers["T1"].reserve_held, Decimal("5.00"))
        self.assertEqual(ledgers["T1"].reserve_released, Decimal("50.00"))
        self.assertEqual(ledgers["T1"].payable_before_split, Decimal("65.00"))
        self.assertEqual(authors["A1"]["payable"], Decimal("65.00"))

    def test_partial_advance_recoupment(self):
        terms = {
            "titles": {
                "T1": {
                    "title_name": "Sample",
                    "authors": [{"id": "A1", "name": "Writer", "split_pct": 100}],
                    "advance_opening_balance_usd": "100.00",
                    "formats": {
                        "ebook": {"rate_basis": "net", "rate_pct": 50}
                    },
                }
            },
            "reserve_releases": {},
        }
        sales = [
            {
                "period": "2026-Q1",
                "title_id": "T1",
                "format": "ebook",
                "channel": "Online store",
                "units": 1,
                "returns": 0,
                "list_price": D("10.00"),
                "net_receipts": D("120.00"),
                "discount_pct": D("0"),
                "currency": "USD",
                "line_no": 2,
            }
        ]
        # Gross 120 * 50% = $60; recoup $60 of $100 advance -> closing $40, payable $0
        _, ledgers, authors = compute_statements(terms, sales)
        self.assertEqual(ledgers["T1"].advance_recouped, Decimal("60.00"))
        self.assertEqual(ledgers["T1"].advance_closing, Decimal("40.00"))
        self.assertEqual(ledgers["T1"].payable_before_split, Decimal("0.00"))
        self.assertEqual(authors["A1"]["payable"], Decimal("0.00"))

    def test_full_advance_recoupment_with_payable(self):
        terms = {
            "titles": {
                "T1": {
                    "title_name": "Sample",
                    "authors": [{"id": "A1", "name": "Writer", "split_pct": 100}],
                    "advance_opening_balance_usd": "40.00",
                    "formats": {
                        "ebook": {"rate_basis": "net", "rate_pct": 50}
                    },
                }
            },
            "reserve_releases": {},
        }
        sales = [
            {
                "period": "2026-Q1",
                "title_id": "T1",
                "format": "ebook",
                "channel": "Online store",
                "units": 1,
                "returns": 0,
                "list_price": D("10.00"),
                "net_receipts": D("120.00"),
                "discount_pct": D("0"),
                "currency": "USD",
                "line_no": 2,
            }
        ]
        # Gross $60; recoup $40; payable $20
        _, ledgers, _ = compute_statements(terms, sales)
        self.assertEqual(ledgers["T1"].advance_closing, Decimal("0.00"))
        self.assertEqual(ledgers["T1"].payable_before_split, Decimal("20.00"))


if __name__ == "__main__":
    unittest.main()
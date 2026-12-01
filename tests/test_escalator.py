import unittest
from decimal import Decimal

from royalty.calculator import allocate_units_across_bands, royalty_for_sale_row
from royalty.money import D


class EscalatorTests(unittest.TestCase):
    def test_allocate_crosses_mid_period_band(self):
        # Prior 4,500 units. Sell 1,000: first 500 fill tier-1 (to 5,000), next 500 tier-2.
        bands = [
            {"up_to_units": 5000, "rate_pct": 10, "label": "tier_1"},
            {"up_to_units": 10000, "rate_pct": 12.5, "label": "tier_2"},
            {"up_to_units": None, "rate_pct": 15, "label": "tier_3"},
        ]
        slices = allocate_units_across_bands(4500, 1000, bands)
        self.assertEqual([(b["label"], u) for b, u in slices], [("tier_1", 500), ("tier_2", 500)])

    def test_escalator_royalty_hand_check(self):
        # 500 @ 10% of list $28 = 500 * 28 * 0.10 = $1,400.00
        # 500 @ 12.5% of list $28 = 500 * 28 * 0.125 = $1,750.00
        # Total expected = $3,150.00
        fmt_cfg = {
            "rate_basis": "list",
            "escalators": [
                {"up_to_units": 5000, "rate_pct": 10, "label": "tier_1"},
                {"up_to_units": 10000, "rate_pct": 12.5, "label": "tier_2"},
                {"up_to_units": None, "rate_pct": 15, "label": "tier_3"},
            ],
            "high_discount_threshold_pct": 55,
            "high_discount_rate_pct": 7.5,
        }
        title_cfg = {"title_name": "Test", "prior_units_sold": {"print_hardcover": 4500}}
        row = {
            "period": "2026-Q1",
            "title_id": "T",
            "format": "print_hardcover",
            "units": 1000,
            "returns": 0,
            "list_price": D("28.00"),
            "net_receipts": D("28000.00"),
            "discount_pct": D("0"),
        }
        prior = {}
        lines = []
        gross = royalty_for_sale_row(row, title_cfg, fmt_cfg, prior, lines)
        self.assertEqual(gross, Decimal("3150.00"))
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0].gross_royalty, Decimal("1400.00"))
        self.assertEqual(lines[1].gross_royalty, Decimal("1750.00"))


if __name__ == "__main__":
    unittest.main()
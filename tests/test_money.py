import unittest
from decimal import Decimal

from royalty.money import D, round_cent, split_amount


class MoneyTests(unittest.TestCase):
    def test_round_half_up_cent(self):
        self.assertEqual(round_cent(D("1.005")), Decimal("1.01"))
        self.assertEqual(round_cent(D("1.004")), Decimal("1.00"))

    def test_split_amounts_sum_to_total(self):
        # $100.01 split 60/40 => $60.01 + $40.00 = $100.01
        # Hand check: 100.01 * 0.6 = 60.006 -> 60.01; remainder 40.00
        shares = split_amount(D("100.01"), [("A", 60), ("B", 40)])
        self.assertEqual(shares["A"], Decimal("60.01"))
        self.assertEqual(shares["B"], Decimal("40.00"))
        self.assertEqual(shares["A"] + shares["B"], Decimal("100.01"))

    def test_split_three_way_rounding(self):
        shares = split_amount(D("10.00"), [("A", 1), ("B", 1), ("C", 1)])
        self.assertEqual(sum(shares.values()), Decimal("10.00"))


if __name__ == "__main__":
    unittest.main()
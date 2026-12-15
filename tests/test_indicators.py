import unittest
from scripts.indicators import (ratio, days, total, sum_same_currency, signed_sum, net_position, delta,
                                product, average)


class Indicators(unittest.TestCase):
    def test_ratio(self):
        self.assertEqual(ratio(20, 100), .2)
        self.assertIsNone(ratio(1, 0))
        self.assertIsNone(ratio(1, -1))

    def test_days(self):
        self.assertEqual(days(10, 100, 360), 36)

    def test_invalid(self):
        for x in (True, None, float('nan'), "10"):
            with self.assertRaises(ValueError):
                ratio(x, 1)
        with self.assertRaises(ValueError):
            days(1, 1, 0)
        with self.assertRaises(ValueError):
            days(-1, 1, 360)

    def test_total(self):
        self.assertEqual(total([400000, 150000]), 550000)
        self.assertIsNone(total([]))
        with self.assertRaises(ValueError):
            total([1, None])

    def test_sum_same_currency(self):
        self.assertEqual(sum_same_currency([(400000, "EUR"), (150000, "eur")]), (550000, "EUR"))
        self.assertIsNone(sum_same_currency([]))
        with self.assertRaises(ValueError):
            sum_same_currency([(400000, "EUR"), (250000, "CHF")])
        with self.assertRaises(ValueError):
            sum_same_currency([(400000, "EUR"), (250000, None)])

    def test_signed_sum(self):
        self.assertEqual(signed_sum([(1, 450000), (1, 160000)]), 610000)
        self.assertEqual(signed_sum([(1, 100), (-1, 30)]), 70)
        self.assertIsNone(signed_sum([]))
        for bad in ([(2, 1)], [(True, 1)], [(1, None)]):
            with self.assertRaises(ValueError):
                signed_sum(bad)

    def test_net_position(self):
        self.assertEqual(net_position(100000, 30000, 45000), 85000)
        with self.assertRaises(ValueError):
            net_position(None, 30000, 45000)

    def test_delta_product_average(self):
        self.assertEqual(delta(1000000, 950000), 50000)
        self.assertEqual(product(1000, 150), 150000)
        self.assertEqual(average(180000, 200000), 190000)
        for f in (delta, product, average):
            with self.assertRaises(ValueError):
                f(1, None)

    def test_overflow(self):
        with self.assertRaises(ValueError):
            product(1e308, 1e308)

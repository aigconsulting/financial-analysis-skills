import unittest
from scripts.indicators import ratio, days
class Indicators(unittest.TestCase):
    def test_ratio(self):
        self.assertEqual(ratio(20,100),.2)
        self.assertIsNone(ratio(1,0))
        self.assertIsNone(ratio(1,-1))
    def test_days(self):
        self.assertEqual(days(10,100,360),36)
    def test_invalid(self):
        for x in (True,None,float('nan')):
            with self.assertRaises(ValueError): ratio(x,1)
        with self.assertRaises(ValueError): days(1,1,0)
        with self.assertRaises(ValueError): days(-1,1,360)

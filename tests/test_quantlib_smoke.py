import importlib.util
import unittest
from cee.quantlib_smoke import benchmark,option

@unittest.skipUnless(importlib.util.find_spec("QuantLib"),"optional pinned QuantLib")
class QuantLibTests(unittest.TestCase):
    def test_analytic_results(self):
        r=benchmark()
        self.assertAlmostEqual(r["discounted_zero_coupon"]["quantlib"],90.48374180359595)
        self.assertTrue(all(x["absolute_error"]<1e-9 for x in r["european_options"].values()))
        self.assertEqual(len(r["rejected"]),3)
    def test_bool_and_out_of_fixture_are_rejected(self):
        for s in (True,float("inf"),1e6):
            with self.subTest(s=s):
                with self.assertRaisesRegex(ValueError,"invalid_synthetic_inputs"):
                    option(s,105,.03,.01,.2,1)

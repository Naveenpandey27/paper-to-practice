import json
import sys
import unittest

sys.path.insert(0, "/workspace")
from inventory import Inventory, OutOfStock  # noqa: E402


class Hidden(unittest.TestCase):
    def test_add_accumulates(self):
        inv = Inventory(); inv.add("a", 2.0, 3); inv.add("a", 2.0, 4)
        self.assertEqual(inv.items["a"].qty, 7)

    def test_total_value(self):
        inv = Inventory(); inv.add("a", 2.5, 4); inv.add("b", 1.0, 1); inv.add("c", 0.1, 3)
        self.assertAlmostEqual(inv.total_value(), 11.3)

    def test_discount(self):
        inv = Inventory(); inv.add("a", 200.0, 1); inv.add("b", 10.0, 2); inv.apply_discount(25)
        self.assertEqual((inv.items["a"].price, inv.items["b"].price), (150.0, 7.5))

    def test_discount_zero_keeps_price(self):
        inv = Inventory(); inv.add("a", 9.99, 1); inv.apply_discount(0)
        self.assertEqual(inv.items["a"].price, 9.99)

    def test_low_stock_sorted_below_threshold(self):
        inv = Inventory(); inv.add("z", 1, 2); inv.add("a", 1, 9); inv.add("m", 1, 4)
        self.assertEqual(inv.low_stock(5), ["m", "z"])

    def test_remove_and_out_of_stock(self):
        inv = Inventory(); inv.add("a", 1.0, 2); inv.remove("a", 2)
        self.assertNotIn("a", inv.items)
        with self.assertRaises(OutOfStock):
            inv.remove("a", 1)

    def test_undo_add_restores_previous_qty(self):
        inv = Inventory(); inv.add("a", 1.0, 3); inv.add("a", 1.0, 2); inv.undo()
        self.assertEqual(inv.items["a"].qty, 3)

    def test_undo_remove_restores_item(self):
        inv = Inventory(); inv.add("a", 4.0, 1); inv.remove("a", 1)
        self.assertTrue(inv.undo())
        self.assertEqual((inv.items["a"].qty, inv.items["a"].price), (1, 4.0))

    def test_undo_does_not_grow_history(self):
        inv = Inventory(); inv.add("a", 1.0, 2); inv.remove("a", 1); inv.undo()
        self.assertEqual(len(inv.history), 1)

    def test_undo_empty(self):
        self.assertFalse(Inventory().undo())


res = unittest.TextTestRunner(stream=open("/dev/null", "w")).run(unittest.defaultTestLoader.loadTestsFromTestCase(Hidden))
failed = [str(t[0]).split()[0] for t in res.failures + res.errors]
total = res.testsRun
print(json.dumps({"score": (total - len(failed)) / total, "details": {"failed": failed}}))

import unittest

from inventory import Inventory, OutOfStock


class StoreTest(unittest.TestCase):
    def test_add_accumulates(self):
        inv = Inventory()
        inv.add("a", 2.0, 3)
        inv.add("a", 2.0, 4)
        self.assertEqual(inv.items["a"].qty, 7)

    def test_total_value_counts_quantity(self):
        inv = Inventory()
        inv.add("a", 2.5, 4)
        inv.add("b", 1.0, 1)
        self.assertEqual(inv.total_value(), 11.0)

    def test_discount(self):
        inv = Inventory()
        inv.add("a", 200.0, 1)
        inv.apply_discount(25)
        self.assertEqual(inv.items["a"].price, 150.0)

    def test_remove_too_many(self):
        inv = Inventory()
        inv.add("a", 1.0, 1)
        with self.assertRaises(OutOfStock):
            inv.remove("a", 2)


if __name__ == "__main__":
    unittest.main()

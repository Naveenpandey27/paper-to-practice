from dataclasses import dataclass, field


class OutOfStock(Exception):
    pass


@dataclass
class Item:
    sku: str
    price: float
    qty: int = 0


@dataclass
class Inventory:
    items: dict = field(default_factory=dict)
    history: list = field(default_factory=list)

    def add(self, sku, price, qty=1):
        if qty <= 0:
            raise ValueError("qty must be positive")
        if sku in self.items:
            self.items[sku].qty = qty
            self.items[sku].price = price
        else:
            self.items[sku] = Item(sku, price, qty)
        self.history.append(("add", sku, qty))

    def remove(self, sku, qty=1):
        item = self.items.get(sku)
        if item is None or item.qty < qty:
            raise OutOfStock(sku)
        item.qty -= qty
        if item.qty == 0:
            del self.items[sku]
        self.history.append(("remove", sku, qty))

    def total_value(self):
        return round(sum(i.price for i in self.items.values()), 2)

    def low_stock(self, threshold=5):
        return sorted(s for s, i in self.items.items() if i.qty < threshold)

    def apply_discount(self, percent):
        if not 0 <= percent <= 100:
            raise ValueError("percent must be within 0..100")
        for item in self.items.values():
            item.price = round(item.price * percent / 100, 2)

    def undo(self):
        if not self.history:
            return False
        op, sku, qty = self.history.pop()
        if op == "add":
            self.items[sku].qty -= qty
            if self.items[sku].qty <= 0:
                del self.items[sku]
        else:
            self.add(sku, self.items[sku].price if sku in self.items else 0.0, qty)
        return True

cd /workspace && python - <<'PY'
p = "inventory/store.py"
s = open(p).read()
s = s.replace("self.items[sku].qty = qty", "self.items[sku].qty += qty")
s = s.replace("sum(i.price for i in", "sum(i.price * i.qty for i in")
s = s.replace("item.price * percent / 100", "item.price * (100 - percent) / 100")
s = s.replace('''            self.add(sku, self.items[sku].price if sku in self.items else 0.0, qty)''',
'''            if sku in self.items:
                self.items[sku].qty += qty
            else:
                self.items[sku] = Item(sku, self._removed_price.get(sku, 0.0), qty)''')
s = s.replace('''        if item.qty == 0:
            del self.items[sku]''', '''        if item.qty == 0:
            self._removed_price[sku] = item.price
            del self.items[sku]''')
s = s.replace("    history: list = field(default_factory=list)\n", "    history: list = field(default_factory=list)\n    _removed_price: dict = field(default_factory=dict)\n")
open(p, "w").write(s)
PY

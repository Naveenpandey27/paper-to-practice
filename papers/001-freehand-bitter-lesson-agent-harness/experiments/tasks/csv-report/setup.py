import csv
import random

rng = random.Random(7)
regions = ["north", "south", "east", "west", "central"]
products = [f"P{n:03d}" for n in range(1, 61)]
price = {p: round(rng.uniform(3, 250), 2) for p in products}
with open("/workspace/sales.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["order_id", "date", "region", "product", "quantity", "unit_price", "status"])
    for i in range(60_000):
        m = rng.randint(1, 12)
        d = rng.randint(1, 28)
        p = rng.choice(products)
        status = rng.choices(["completed", "refunded", "cancelled"], [90, 6, 4])[0]
        region = rng.choice(regions)
        if rng.random() < 0.01:
            region = region.upper()  # dirty data: inconsistent case
        w.writerow([f"O{i:06d}", f"2026-{m:02d}-{d:02d}", region, p, rng.randint(1, 9), price[p], status])

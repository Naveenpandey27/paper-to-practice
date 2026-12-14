import csv
from collections import defaultdict


def expected(path="/workspace/sales.csv"):
    reg, prod, mon, n = defaultdict(float), defaultdict(float), defaultdict(float), 0
    for r in csv.DictReader(open(path)):
        if r["status"] != "completed":
            continue
        v = int(r["quantity"]) * float(r["unit_price"])
        reg[r["region"].lower()] += v
        prod[r["product"]] += v
        mon[r["date"][:7]] += v
        n += 1
    return {
        "revenue_by_region": {k: round(v, 2) for k, v in sorted(reg.items())},
        "top_products": [p for p, _ in sorted(prod.items(), key=lambda kv: -kv[1])[:3]],
        "monthly_revenue": {k: round(v, 2) for k, v in sorted(mon.items())},
        "completed_orders": n,
    }

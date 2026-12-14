import json
import sys

sys.path.insert(0, "/verifier")
from expected import expected  # noqa: E402


def close(a, b):
    try:
        return abs(float(a) - float(b)) <= 0.011
    except (TypeError, ValueError):
        return False


exp = expected()
try:
    got = json.load(open("/workspace/report.json"))
except Exception as e:
    print(json.dumps({"score": 0.0, "details": {"error": str(e)}}))
    sys.exit()
checks = {
    "revenue_by_region": isinstance(got.get("revenue_by_region"), dict)
    and set(got["revenue_by_region"]) == set(exp["revenue_by_region"])
    and all(close(got["revenue_by_region"][k], v) for k, v in exp["revenue_by_region"].items()),
    "top_products": got.get("top_products") == exp["top_products"],
    "monthly_revenue": isinstance(got.get("monthly_revenue"), dict)
    and set(got["monthly_revenue"]) == set(exp["monthly_revenue"])
    and all(close(got["monthly_revenue"][k], v) for k, v in exp["monthly_revenue"].items()),
    "completed_orders": got.get("completed_orders") == exp["completed_orders"],
}
print(json.dumps({"score": sum(checks.values()) / len(checks), "details": {"checks": checks}}))

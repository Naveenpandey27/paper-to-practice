import json
import sys

sys.path.insert(0, "/verifier")
from expected import expected  # noqa: E402

exp = expected()
try:
    got = json.load(open("/workspace/answer.json"))
except Exception as e:
    print(json.dumps({"score": 0.0, "details": {"error": str(e)}}))
    sys.exit()
checks = {}
for k, v in exp.items():
    if isinstance(v, float):
        try:
            checks[k] = abs(float(got.get(k)) - v) <= 0.011
        except (TypeError, ValueError):
            checks[k] = False
    else:
        checks[k] = got.get(k) == v
print(json.dumps({"score": sum(checks.values()) / len(checks), "details": {"checks": checks, "expected": exp}}))

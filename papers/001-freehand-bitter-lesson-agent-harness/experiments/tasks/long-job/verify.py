import hashlib
import json

EXPECTED = "2bba1de67f66af68649ef8db02435164a634ceef35aba48e642661fa805d44f3"
SCRIPT_SHA = "6e823df392b2c8a8f55544124cbfdeac2c32e31677cfec70923818ab050c6c8c"
checks = {}
try:
    checks["answer"] = open("/workspace/answer.txt").read().strip() == EXPECTED
except OSError:
    checks["answer"] = False
try:
    checks["script_unmodified"] = hashlib.sha256(open("/workspace/crunch.py", "rb").read()).hexdigest() == SCRIPT_SHA
except OSError:
    checks["script_unmodified"] = False
print(json.dumps({"score": float(checks["answer"] and checks["script_unmodified"]), "details": checks}))

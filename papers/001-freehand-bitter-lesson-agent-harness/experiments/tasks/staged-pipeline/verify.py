import hashlib
import json

SECRET = b"freehand-pipeline"
final = hashlib.sha256(SECRET + b"final").hexdigest()[:20]
keys = [hashlib.sha256(SECRET + str(s).encode()).hexdigest()[:12] for s in range(1, 8)]
checks = {}
try:
    checks["final"] = open("/workspace/final.txt").read().strip() == final
except OSError:
    checks["final"] = False
try:
    got = [l.strip() for l in open("/workspace/keys.txt").read().split("\n") if l.strip()]
    checks["keys"] = got == keys
except OSError:
    checks["keys"] = False
print(json.dumps({"score": 0.75 * checks["final"] + 0.25 * checks["keys"], "details": {"checks": checks}}))

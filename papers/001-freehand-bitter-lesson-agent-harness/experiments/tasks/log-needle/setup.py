import os
import random

rng = random.Random(20261201)
os.makedirs("/workspace/logs", exist_ok=True)
services = ["auth", "billing", "search", "gateway", "inventory", "notify"]
levels = ["INFO"] * 30 + ["DEBUG"] * 12 + ["WARN"] * 4 + ["ERROR"] * 2
codes = ["E101", "E204", "E330", "E404", "E512", "E777"]
weights = [5, 9, 3, 14, 6, 2]
with open("/workspace/logs/app.log", "w") as f:
    for i in range(450_000):
        ts = f"2026-11-{1 + i // 20000:02d}T{(i // 900) % 24:02d}:{(i // 15) % 60:02d}:{i % 60:02d}Z"
        svc = rng.choice(services)
        lvl = rng.choice(levels)
        rid = f"req-{rng.getrandbits(40):010x}"
        lat = int(rng.lognormvariate(3.5, 0.9))
        msg = f"{ts} {lvl:5s} service={svc} request_id={rid} latency_ms={lat}"
        if lvl == "ERROR":
            msg += f" code={rng.choices(codes, weights)[0]} msg=\"operation failed\""
        else:
            msg += " msg=\"" + rng.choice(["ok", "cache hit", "cache miss", "retrying upstream", "slow query"]) + "\""
        f.write(msg + "\n")

import re
from collections import Counter


def expected(path="/workspace/logs/app.log"):
    billing, best, best_lat, codes = 0, None, -1, Counter()
    pat = re.compile(r" (\w+)\s+service=(\w+) request_id=(\S+) latency_ms=(\d+)(?: code=(\w+))?")
    with open(path) as f:
        for line in f:
            m = pat.search(line)
            lvl, svc, rid, lat, code = m.groups()
            lat = int(lat)
            if lvl == "ERROR":
                codes[code] += 1
                if svc == "billing":
                    billing += 1
            if svc == "auth" and lat > best_lat:
                best, best_lat = rid, lat
    return {"billing_errors": billing, "slowest_auth_request": best,
            "most_common_error_code": codes.most_common(1)[0][0]}

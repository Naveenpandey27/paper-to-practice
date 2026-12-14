cat > /workspace/wordfreq.py <<'PY'
import argparse, json, os, re, sys
from collections import Counter
ap = argparse.ArgumentParser()
ap.add_argument("file"); ap.add_argument("--top", type=int, default=10); ap.add_argument("--min-len", type=int, default=1)
ap.add_argument("--ignore-case", action="store_true"); ap.add_argument("--json", action="store_true")
a = ap.parse_args()
if not os.path.exists(a.file):
    print(f"error: no such file: {a.file}", file=sys.stderr); sys.exit(2)
ws = re.findall(r"[A-Za-z]+", open(a.file).read())
if a.ignore_case: ws = [w.lower() for w in ws]
top = sorted(Counter(w for w in ws if len(w) >= a.min_len).items(), key=lambda kv: (-kv[1], kv[0]))[:a.top]
print(json.dumps([list(t) for t in top]) if a.json else "\n".join(f"{w}\t{c}" for w, c in top))
PY

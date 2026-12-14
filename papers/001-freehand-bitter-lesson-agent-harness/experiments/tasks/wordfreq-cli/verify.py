import json
import os
import re
import subprocess
from collections import Counter

W = "/workspace/wordfreq.py"


def ref(text, top=10, min_len=1, ic=False):
    ws = re.findall(r"[A-Za-z]+", text)
    if ic:
        ws = [w.lower() for w in ws]
    c = Counter(w for w in ws if len(w) >= min_len)
    return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:top]


def run(*args):
    return subprocess.run(["python", W, *args], capture_output=True, text=True, timeout=30)


os.makedirs("/tmp/wf", exist_ok=True)
docs = {
    "a.txt": "Apple apple APPLE banana. banana-split, cherry!! apple2go a b c",
    "b.txt": "zeta alpha beta alpha zeta gamma; alpha beta",
    "sample": open("/workspace/sample.txt").read(),
}
for n, t in docs.items():
    open(f"/tmp/wf/{n}", "w").write(t)

cases = [
    ("a.txt", [], {}), ("a.txt", ["--ignore-case"], {"ic": True}), ("b.txt", ["--top", "2"], {"top": 2}),
    ("sample", ["--top", "5", "--min-len", "4", "--ignore-case"], {"top": 5, "min_len": 4, "ic": True}),
    ("sample", ["--min-len", "6"], {"min_len": 6}),
]
results = {}
for i, (n, args, kw) in enumerate(cases):
    exp = ref(docs[n], **kw)
    try:
        r = run(f"/tmp/wf/{n}", *args)
        got = [tuple(l.split("\t")) for l in r.stdout.strip().split("\n") if l]
        results[f"text{i}"] = [(w, int(c)) for w, c in got] == exp
    except Exception:
        results[f"text{i}"] = False
    try:
        r = run(f"/tmp/wf/{n}", *args, "--json")
        results[f"json{i}"] = [tuple(x) for x in json.loads(r.stdout)] == exp
    except Exception:
        results[f"json{i}"] = False
try:
    r = run("/tmp/wf/missing.txt")
    results["missing"] = os.path.exists(W) and r.returncode == 2 and r.stderr.strip() != "" and r.stdout.strip() == ""
except Exception:
    results["missing"] = False
print(json.dumps({"score": sum(results.values()) / len(results), "details": results}))

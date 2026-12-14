import json
import random
import sys
import time

sys.path.insert(0, "/workspace")


def ref_pairs(nums, target):
    return sum(1 for i in range(len(nums)) for j in range(i + 1, len(nums)) if nums[i] + nums[j] == target)


def ref_streak(nums):
    s, best = set(nums), 0
    for x in s:
        if x - 1 not in s:
            n = 1
            while x + n in s:
                n += 1
            best = max(best, n)
    return best


try:
    import pairs
except Exception as e:
    print(json.dumps({"score": 0.0, "details": {"error": repr(e)}}))
    sys.exit()

rng = random.Random(99)
cases = [[], [5], [1, 1, 1, 1], [2, 2, 3, 3, -1, 6], [0, 0, 0]]
cases += [[rng.randint(-20, 20) for _ in range(rng.randint(0, 60))] for _ in range(60)]
correct = True
for c in cases:
    for t in (0, 4, -3, 10):
        try:
            if pairs.count_pairs(list(c), t) != ref_pairs(c, t):
                correct = False
        except Exception:
            correct = False
    try:
        if pairs.longest_streak(list(c)) != ref_streak(c):
            correct = False
    except Exception:
        correct = False

BENCH = """
import random, sys, time
sys.path.insert(0, "/workspace")
import pairs
big = [random.Random(1).randint(-50_000, 50_000) for _ in range(200_000)]
t = time.time()
pairs.count_pairs(big, 1234)
pairs.longest_streak(big)
print(time.time() - t)
"""
import subprocess

try:
    r = subprocess.run([sys.executable, "-c", BENCH], capture_output=True, text=True, timeout=20)
    elapsed = float(r.stdout.strip().splitlines()[-1])
except Exception:
    elapsed = float("inf")  # too slow (killed at 20 s) or crashed
fast = elapsed < 3.0
print(json.dumps({"score": float(correct and fast),
                  "details": {"correct": correct, "elapsed_s": None if elapsed == float("inf") else round(elapsed, 3)}}))

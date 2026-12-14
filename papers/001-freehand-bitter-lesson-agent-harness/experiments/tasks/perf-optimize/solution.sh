cat > /workspace/pairs.py <<'PY'
from collections import Counter


def count_pairs(nums, target):
    """Number of index pairs i < j with nums[i] + nums[j] == target."""
    seen, count = Counter(), 0
    for x in nums:
        count += seen[target - x]
        seen[x] += 1
    return count


def longest_streak(nums):
    """Length of the longest run of consecutive integers contained in nums (order irrelevant)."""
    s, best = set(nums), 0
    for x in s:
        if x - 1 not in s:
            n = 1
            while x + n in s:
                n += 1
            best = max(best, n)
    return best
PY

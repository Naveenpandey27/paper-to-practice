import random
import time

from pairs import count_pairs, longest_streak

rng = random.Random(1)
nums = [rng.randint(-50_000, 50_000) for _ in range(200_000)]
t = time.time()
print("pairs:", count_pairs(nums, 1234))
print("streak:", longest_streak(nums))
print(f"elapsed: {time.time() - t:.2f}s")

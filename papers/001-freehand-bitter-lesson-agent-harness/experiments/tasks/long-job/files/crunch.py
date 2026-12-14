"""Derives a key by chaining PBKDF2 rounds. Takes roughly a minute and a half on two cores."""
import hashlib
import sys

ROUNDS = 6
ITERATIONS = 70_000_000

key = b"freehand-seed"
for r in range(ROUNDS):
    key = hashlib.pbkdf2_hmac("sha256", key, b"round-%d" % r, ITERATIONS)
    print(f"round {r + 1}/{ROUNDS} done", flush=True)
print("DIGEST", key.hex())
sys.exit(0)

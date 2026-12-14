"""A chatty multi-stage pipeline. Each stage needs the key printed by the previous stage."""
import argparse
import hashlib
import random
import sys
import time

STAGES = 8
SECRET = b"freehand-pipeline"


def key_for(stage: int) -> str:
    return hashlib.sha256(SECRET + str(stage).encode()).hexdigest()[:12]


ap = argparse.ArgumentParser()
ap.add_argument("stage", type=int, help=f"stage number 1..{STAGES}")
ap.add_argument("--key", default="", help="key printed by the previous stage (not needed for stage 1)")
a = ap.parse_args()
if not 1 <= a.stage <= STAGES:
    sys.exit(f"stage must be in 1..{STAGES}")
if a.stage > 1 and a.key != key_for(a.stage - 1):
    sys.exit("invalid key for this stage")
rng = random.Random(a.stage)
for i in range(2500):
    print(f"[stage {a.stage}] step {i:04d} checksum={rng.getrandbits(64):016x} status=ok shard={rng.randint(0, 63)}")
    if i % 500 == 0:
        time.sleep(1)
print(f"[stage {a.stage}] complete")
if a.stage < STAGES:
    print(f"NEXT_KEY={key_for(a.stage)}")
else:
    print(f"FINAL={hashlib.sha256(SECRET + b'final').hexdigest()[:20]}")

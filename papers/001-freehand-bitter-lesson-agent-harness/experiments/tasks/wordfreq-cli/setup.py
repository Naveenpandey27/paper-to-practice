import random

rng = random.Random(3)
words = ("the river ran past an old mill where Ada and the miller argued about grain prices "
         "while rain fell on slate roofs and children counted boats").split()
with open("/workspace/sample.txt", "w") as f:
    for _ in range(400):
        line = " ".join(rng.choice(words).capitalize() if rng.random() < 0.2 else rng.choice(words)
                        for _ in range(rng.randint(5, 14)))
        f.write(line + rng.choice([".", ",", "!", "?", ";"]) + "\n")

"""Run one task in a fresh Docker sandbox:  python -m freehand "task text" [--variant freehand]"""

import argparse
import json
import sys

from . import Agent, AnthropicClient, DockerSandbox, load_config


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="freehand")
    ap.add_argument("task", help="task instruction (or @file to read it from a file)")
    ap.add_argument("--variant", default="freehand")
    ap.add_argument("--model", default=None)
    ap.add_argument("--image", default="python:3.12-slim")
    ap.add_argument("--max-cost", type=float, default=None)
    ap.add_argument("--out", default=None, help="write the run record (JSON) here")
    a = ap.parse_args(argv)
    task = open(a.task[1:], encoding="utf-8").read() if a.task.startswith("@") else a.task
    overrides = {k: v for k, v in {"model": a.model, "max_cost_usd": a.max_cost}.items() if v is not None}
    cfg = load_config(a.variant, overrides)
    client = AnthropicClient(model=cfg.model, effort=cfg.effort, max_tokens=cfg.max_tokens, fallbacks=cfg.fallbacks)
    with DockerSandbox(image=a.image) as sb:
        res = Agent(cfg, client, sb).run(task)
    print(res.final_text)
    print(json.dumps(res.totals, indent=1), file=sys.stderr)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump({"config": cfg.to_dict(), **res.to_dict(include_messages=True)}, f, indent=1)
    return 0 if res.status == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())

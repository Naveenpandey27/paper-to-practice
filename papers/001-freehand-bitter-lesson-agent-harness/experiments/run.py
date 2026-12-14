"""Experiment runner: (variant x task x round) jobs, each in a fresh Docker container.

  python run.py experiment-01 --mode smoke          # scripted model runs reference solutions (free)
  python run.py experiment-01 --estimate            # job count and cost range, no calls
  python run.py experiment-01 --mode api --budget 40 --workers 3

Results go to ../results/metrics/<experiment>/<variant>/<task>/round-<k>.json (+ .messages.json.gz).
Existing results are skipped, so an interrupted experiment resumes where it stopped.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent
sys.path.insert(0, str(PAPER / "implementation" / "src"))

from freehand import Agent, AnthropicClient, DockerSandbox, ScriptedClient, bash_call, final, load_config  # noqa: E402
from freehand import __version__ as harness_version  # noqa: E402

TASKS = HERE / "tasks"
RESULTS = PAPER / "results" / "metrics"
IMAGE = "python:3.12-slim"
VERIFIER_FILES = ("verify.py", "expected.py")


def list_tasks() -> list[str]:
    return sorted(p.name for p in TASKS.iterdir() if (p / "task.md").exists())


def prepare(sb: DockerSandbox, task: str) -> None:
    tdir = TASKS / task
    if (tdir / "files").is_dir():
        sb.copy_in(str(tdir / "files"), sb.workdir)
    if (tdir / "setup.py").exists():
        sb.write_file("/tmp/setup.py", (tdir / "setup.py").read_bytes())
        r = sb.exec_as_root("cd /workspace && python /tmp/setup.py && rm /tmp/setup.py", timeout_s=600)
        if r.exit_code != 0:
            raise RuntimeError(f"setup failed for {task}: {r.output[-2000:]}")


def install_verifier(sb: DockerSandbox, task: str) -> None:
    for name in VERIFIER_FILES:
        p = TASKS / task / name
        if p.exists():
            sb.write_file(f"/verifier/{name}", p.read_bytes())


def verify(sb: DockerSandbox, task: str) -> dict:
    install_verifier(sb, task)
    r = sb.exec_as_root("cd /workspace && python /verifier/verify.py", timeout_s=900)
    lines = [l for l in r.output.strip().splitlines() if l.startswith("{")]
    if not lines:
        return {"score": 0.0, "details": {"verifier_error": r.output[-2000:]}}
    return json.loads(lines[-1])


def smoke_client(task: str, allow_timeout: bool) -> ScriptedClient:
    """A scripted 'model' that runs the reference solution: validates task, sandbox and verifier for free."""
    script = (TASKS / task / "solution.sh").read_text(encoding="utf-8")
    return ScriptedClient([bash_call(script, timeout_s=900 if allow_timeout else None), final("reference solution applied")])


class Budget:
    def __init__(self, limit: float | None):
        self.limit, self.spent, self.lock = limit, 0.0, threading.Lock()

    def add(self, x: float) -> None:
        with self.lock:
            self.spent += x

    def exhausted(self) -> bool:
        return self.limit is not None and self.spent >= self.limit


def run_job(exp: dict, variant: str, task: str, rnd: int, mode: str, out: Path, budget: Budget) -> dict:
    if budget.exhausted():
        return {"skipped": "budget"}
    overrides = dict(exp.get("overrides", {}))
    if exp.get("model"):
        overrides["model"] = exp["model"]
    cfg = load_config(variant, overrides)
    task_text = (TASKS / task / "task.md").read_text(encoding="utf-8")
    t0 = time.time()
    with DockerSandbox(image=IMAGE, cpus=exp.get("cpus", 2.0), memory=exp.get("memory", "4g")) as sb:
        prepare(sb, task)
        if mode == "smoke":
            install_verifier(sb, task)  # reference solutions may reuse the verifier's helpers
            client = smoke_client(task, cfg.allow_timeout_param)
        else:
            client = AnthropicClient(model=cfg.model, effort=cfg.effort, max_tokens=cfg.max_tokens,
                                     fallbacks=cfg.fallbacks)
        res = Agent(cfg, client, sb).run(task_text)
        verdict = verify(sb, task)
    budget.add(res.totals.get("cost_usd", 0.0))
    record = {
        "experiment": exp["name"], "variant": variant, "task": task, "round": rnd, "mode": mode,
        "harness_version": harness_version, "image": IMAGE, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t0)),
        "config": cfg.to_dict(), "score": verdict.get("score", 0.0), "verdict": verdict,
        **res.to_dict(include_messages=False), "job_wall_s": round(time.time() - t0, 1),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1), encoding="utf-8")
    with gzip.open(out.with_suffix(".messages.json.gz"), "wt", encoding="utf-8") as f:
        json.dump(res.messages, f)
    return record


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", help="folder under experiments/ holding config.json")
    ap.add_argument("--mode", choices=["smoke", "api"], default="smoke")
    ap.add_argument("--tasks", default=None, help="comma-separated subset")
    ap.add_argument("--variants", default=None, help="comma-separated subset")
    ap.add_argument("--rounds", type=int, default=None)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--budget", type=float, default=None, help="stop launching jobs after this many USD")
    ap.add_argument("--estimate", action="store_true")
    a = ap.parse_args(argv)

    exp = json.loads((HERE / a.experiment / "config.json").read_text(encoding="utf-8"))
    exp["name"] = a.experiment
    tasks = a.tasks.split(",") if a.tasks else (list_tasks() if exp.get("tasks", "all") == "all" else exp["tasks"])
    variants = a.variants.split(",") if a.variants else exp["variants"]
    rounds = a.rounds or exp.get("rounds", 1)
    tag = "smoke" if a.mode == "smoke" else exp.get("model", "claude-opus-5-5")
    base = RESULTS / a.experiment / tag

    jobs = [(v, t, r) for r in range(1, rounds + 1) for v in variants for t in tasks]
    todo = [j for j in jobs if not (base / j[0] / j[1] / f"round-{j[2]}.json").exists()]
    print(f"{a.experiment}: {len(jobs)} jobs ({len(variants)} variants x {len(tasks)} tasks x {rounds} rounds), "
          f"{len(todo)} to run, mode={a.mode}")
    if a.estimate:
        lo, hi = exp.get("est_cost_per_run_usd", [0.2, 1.5])
        print(f"estimated API cost: ${lo * len(todo):.0f} - ${hi * len(todo):.0f} "
              f"(assumes ${lo}-${hi} per run; refine with a pilot)")
        return 0
    if a.mode == "api" and a.budget is None:
        print("refusing to run API jobs without --budget", file=sys.stderr)
        return 2

    budget = Budget(a.budget)
    failures = 0
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        futs = {pool.submit(run_job, exp, v, t, r, a.mode, base / v / t / f"round-{r}.json", budget): (v, t, r)
                for v, t, r in todo}
        for f in as_completed(futs):
            v, t, r = futs[f]
            try:
                rec = f.result()
                if "skipped" in rec:
                    print(f"  skip  {v:20s} {t:18s} r{r}  (budget reached)")
                    continue
                tot = rec["totals"]
                print(f"  done  {v:20s} {t:18s} r{r}  score={rec['score']:.2f}  status={rec['status']:9s} "
                      f"turns={tot['turns']:3d}  ${tot['cost_usd']:.2f}  {rec['job_wall_s']:.0f}s  "
                      f"[spent ${budget.spent:.2f}]", flush=True)
            except Exception:
                failures += 1
                print(f"  FAIL  {v} {t} r{r}\n{traceback.format_exc()}", flush=True)
    print(f"finished; spent ${budget.spent:.2f}; {failures} infrastructure failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

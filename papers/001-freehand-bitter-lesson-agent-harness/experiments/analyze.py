"""Summarise an experiment: tables, paired statistics (paper Appendix G.1, scaled down) and figures.

  python analyze.py experiment-01 [--tag claude-opus-5-5] [--baseline freehand]

Writes results/metrics/<exp>/<tag>/summary.{md,json} and results/visualizations/<exp>-*.png
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent
METRICS = PAPER / "results" / "metrics"
VIS = PAPER / "results" / "visualizations"

# Categorical slots 1-4 of the reference palette (validated: CVD dE >= 11.8; sub-3:1 contrast
# for slots 2-4, so every chart is direct-labelled and summary.md carries the table view).
COLORS = {"freehand": "#257de0", "fixed-timeout": "#f47230", "prescriptive": "#00b894", "no-self-management": "#f2a600"}
ORDER = list(COLORS)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def load(exp: str, tag: str) -> list[dict]:
    recs = []
    for p in sorted((METRICS / exp / tag).glob("*/*/round-*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        r["_path"] = str(p)
        recs.append(r)
    return recs


# --------------------------------------------------------------------------------- statistics
def per_task_means(recs, key):
    d = defaultdict(list)
    for r in recs:
        d[r["task"]].append(key(r))
    return {t: st.mean(v) for t, v in d.items()}


def paired(recs_f, recs_b, key, B=20000, seed=20261201):
    """Task-level paired difference, two-level cluster bootstrap CI, sign-flip permutation p."""
    by_f, by_b = defaultdict(list), defaultdict(list)
    for r in recs_f:
        by_f[r["task"]].append(key(r))
    for r in recs_b:
        by_b[r["task"]].append(key(r))
    tasks = sorted(set(by_f) & set(by_b))
    if not tasks:
        return None
    d = [st.mean(by_f[t]) - st.mean(by_b[t]) for t in tasks]
    obs = st.mean(d)
    rng = random.Random(seed)
    boots = []
    for _ in range(B):
        ts = [rng.choice(tasks) for _ in tasks]
        diff = [st.mean(rng.choices(by_f[t], k=len(by_f[t]))) - st.mean(rng.choices(by_b[t], k=len(by_b[t]))) for t in ts]
        boots.append(st.mean(diff))
    boots.sort()
    lo, hi = boots[int(0.025 * B)], boots[int(0.975 * B) - 1]
    extreme = sum(1 for _ in range(B) if abs(st.mean([x if rng.random() < 0.5 else -x for x in d])) >= abs(obs) - 1e-12)
    p = (1 + extreme) / (B + 1)
    wins = sum(x > 1e-9 for x in d), sum(abs(x) <= 1e-9 for x in d), sum(x < -1e-9 for x in d)
    return {"delta": obs, "ci": [lo, hi], "p": p, "n_tasks": len(tasks), "w_t_l": wins}


def variant_summary(recs):
    rounds = defaultdict(list)
    for r in recs:
        rounds[r["round"]].append(r["score"])
    round_means = [st.mean(v) for v in rounds.values()]
    T = lambda k: [r["totals"].get(k, 0) for r in recs]  # noqa: E731
    calls = [c for r in recs for t in r["turns"] for c in t["calls"]]
    return {
        "runs": len(recs),
        "score_pct": 100 * st.mean(r["score"] for r in recs),
        "score_round_sd_pct": 100 * (st.stdev(round_means) if len(round_means) > 1 else 0.0),
        "cost_usd": st.mean(T("cost_usd")),
        "turns": st.mean(T("turns")),
        "input_mtok": st.mean(T("input_tokens_total")) / 1e6,
        "output_ktok": st.mean(T("output_tokens_total")) / 1e3,
        "peak_context_ktok": st.mean(T("peak_context_tokens")) / 1e3,
        "wall_min": st.mean(T("wall_s")) / 60,
        "tool_calls": st.mean(T("tool_calls")),
        "timeouts": st.mean(T("timeouts")),
        "edits_adopted": st.mean(T("edits_adopted")),
        "tasks_with_edits_pct": 100 * st.mean(1.0 if r["totals"].get("edits_adopted", 0) else 0.0 for r in recs),
        "thinking_dropped": st.mean(T("thinking_dropped")),
        "compactions": st.mean(T("compactions")),
        "fallback_runs": sum(1 for r in recs if r["totals"].get("fallback_turns", 0)),
        "non_completed": sum(1 for r in recs if r["status"] != "completed"),
        "custom_timeouts_pct": 100 * (sum(1 for c in calls if c.get("requested_timeout") is not None) / max(1, sum(1 for c in calls if c.get("tool") == "bash"))),
        "max_requested_timeout_s": max((c.get("requested_timeout") or 0 for c in calls), default=0),
    }


# ------------------------------------------------------------------------------------ figures
def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def fig_score_cost(summ, exp, path):
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=150)
    _style(ax)
    for v in [v for v in ORDER if v in summ]:
        s = summ[v]
        ax.errorbar(s["cost_usd"], s["score_pct"], yerr=s["score_round_sd_pct"], fmt="o", ms=9, color=COLORS[v],
                    mec="white", mew=2, ecolor=COLORS[v], elinewidth=2, capsize=0, zorder=3)
        ax.annotate(f"{v}\n{s['score_pct']:.1f}% · ${s['cost_usd']:.2f}", (s["cost_usd"], s["score_pct"]),
                    xytext=(10, -4), textcoords="offset points", fontsize=9, color=INK, va="center")
    ax.margins(y=0.15)
    ax.set_xlabel("Mean cost per task (USD)", color=INK2, fontsize=10)
    ax.set_ylabel("Mean score (%)", color=INK2, fontsize=10)
    ax.set_title(f"{exp}: score vs cost (bars = SD across rounds)", color=INK, fontsize=11, loc="left")
    xs = [summ[v]["cost_usd"] for v in summ]
    ax.set_xlim(0, (max(xs) * 1.6) if xs and max(xs) > 0 else 1)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_task_cost(recs_by_v, exp, path):
    import matplotlib.pyplot as plt

    variants = [v for v in ORDER if v in recs_by_v]
    tasks = sorted({r["task"] for rs in recs_by_v.values() for r in rs})
    fig, ax = plt.subplots(figsize=(7.2, 0.5 + 0.42 * len(tasks) * len(variants) / 2 + 1), dpi=150)
    _style(ax)
    ax.grid(True, axis="x", color=GRID)
    ax.grid(False, axis="y")
    h = 0.8 / len(variants)
    for i, v in enumerate(variants):
        m = per_task_means(recs_by_v[v], lambda r: r["totals"]["cost_usd"])
        ys = [k + (len(variants) - 1 - i) * h for k in range(len(tasks))]
        ax.barh(ys, [m.get(t, 0) for t in tasks], height=h - 0.03, color=COLORS[v], label=v, edgecolor="white", linewidth=1)
    ax.set_yticks([k + 0.4 - h / 2 for k in range(len(tasks))], tasks, color=INK)
    ax.invert_yaxis()
    ax.set_xlabel("Mean cost per run (USD)", color=INK2, fontsize=10)
    ax.set_title(f"{exp}: cost per task", color=INK, fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_context(recs_by_v, exp, task, path):
    """Active context per turn for one task, one run per variant (cf. paper Fig. 6b)."""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.8, 3.8), dpi=150)
    _style(ax)
    drew = False
    for v in [v for v in ORDER if v in recs_by_v]:
        runs = [r for r in recs_by_v[v] if r["task"] == task]
        if not runs:
            continue
        r = min(runs, key=lambda r: r["round"])
        ys = [t["context_tokens"] / 1e3 for t in r["turns"]]
        xs = list(range(1, len(ys) + 1))
        ax.plot(xs, ys, color=COLORS[v], linewidth=2)
        ax.annotate(f"{v} (peak {max(ys):.0f}K, ${r['totals']['cost_usd']:.2f})", (xs[-1], ys[-1]),
                    xytext=(6, 0), textcoords="offset points", fontsize=9, color=INK, va="center")
        edits = [i + 1 for i, t in enumerate(r["turns"]) if (t.get("edit") or {}).get("adopted")]
        ax.scatter(edits, [ys[i - 1] for i in edits], s=36, color=COLORS[v], edgecolor="white", linewidth=2, zorder=3)
        drew = True
    if not drew:
        plt.close(fig)
        return False
    ax.set_xlabel("Model turn", color=INK2, fontsize=10)
    ax.set_ylabel("Active context (K tokens)", color=INK2, fontsize=10)
    ax.set_title(f"{exp} · {task}: context per turn (dots = transcript edits)", color=INK, fontsize=11, loc="left")
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return True


def _fmt_ratio(x):
    return "n/a" if x is None else f"{x:.2f}"


# ----------------------------------------------------------------------------------- report
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment")
    ap.add_argument("--tag", default="claude-opus-5-5")
    ap.add_argument("--baseline", default="freehand", help="variant every other variant is compared against")
    ap.add_argument("--context-task", default="staged-pipeline")
    a = ap.parse_args(argv)

    recs = load(a.experiment, a.tag)
    if not recs:
        print("no results")
        return 1
    by_v = defaultdict(list)
    for r in recs:
        by_v[r["variant"]].append(r)
    summ = {v: variant_summary(rs) for v, rs in by_v.items()}
    comps = {}
    for v in by_v:
        if v == a.baseline or a.baseline not in by_v:
            continue
        sc = paired(by_v[a.baseline], by_v[v], lambda r: 100 * r["score"])
        cf, cb = st.mean(r["totals"]["cost_usd"] for r in by_v[a.baseline]), st.mean(r["totals"]["cost_usd"] for r in by_v[v])
        comps[v] = {"score": sc, "cost_ratio": (cf / cb) if cb else None}

    tasks = sorted({r["task"] for r in recs})
    variants = [v for v in ORDER if v in by_v]
    L = [f"# {a.experiment} — {a.tag}", "",
         f"{len(recs)} runs · {len(variants)} variants · {len(tasks)} tasks. Score = verifier score in [0,1] ×100. "
         "Cost at list prices. SD is across round means.", "", "## Per variant", "",
         "| variant | score % | ± SD | cost $ | turns | input Mtok | peak ctx Ktok | wall min | tool calls | timeouts | edits | tasks w/ edits % | thinking dropped | compactions | non-completed |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in variants:
        s = summ[v]
        L.append(f"| {v} | {s['score_pct']:.1f} | {s['score_round_sd_pct']:.1f} | {s['cost_usd']:.3f} | {s['turns']:.1f} | "
                 f"{s['input_mtok']:.3f} | {s['peak_context_ktok']:.1f} | {s['wall_min']:.1f} | {s['tool_calls']:.1f} | "
                 f"{s['timeouts']:.2f} | {s['edits_adopted']:.2f} | {s['tasks_with_edits_pct']:.0f} | {s['thinking_dropped']:.2f} | "
                 f"{s['compactions']:.2f} | {s['non_completed']} |")
    if comps:
        L += ["", f"## Paired comparison vs `{a.baseline}` (task-level; Δ = {a.baseline} − variant)", "",
              "| variant | Δ score (pp) | 95% CI | sign-flip p | W/T/L | cost ratio R |", "|---|---|---|---|---|---|"]
        for v, c in comps.items():
            s = c["score"]
            L.append(f"| {v} | {s['delta']:+.1f} | [{s['ci'][0]:+.1f}, {s['ci'][1]:+.1f}] | {s['p']:.3f} | "
                     f"{'/'.join(map(str, s['w_t_l']))} | {_fmt_ratio(c['cost_ratio'])} |")
        L += ["", f"With {len(tasks)} tasks the test has little power: treat p-values as descriptive, not as significance claims."]
    L += ["", "## Per task (mean score % / mean cost $)", "", "| task | " + " | ".join(variants) + " |",
          "|---|" + "---|" * len(variants)]
    pts = {v: (per_task_means(by_v[v], lambda r: 100 * r["score"]), per_task_means(by_v[v], lambda r: r["totals"]["cost_usd"]))
           for v in variants}
    for t in tasks:
        L.append(f"| {t} | " + " | ".join(f"{pts[v][0].get(t, float('nan')):.0f} / {pts[v][1].get(t, float('nan')):.2f}" for v in variants) + " |")

    VIS.mkdir(parents=True, exist_ok=True)
    figs = []
    try:
        f1 = VIS / f"{a.experiment}-{a.tag}-score-vs-cost.png"
        fig_score_cost(summ, a.experiment, f1)
        f2 = VIS / f"{a.experiment}-{a.tag}-cost-per-task.png"
        fig_task_cost(by_v, a.experiment, f2)
        figs += [f1, f2]
        f3 = VIS / f"{a.experiment}-{a.tag}-context-{a.context_task}.png"
        if fig_context(by_v, a.experiment, a.context_task, f3):
            figs.append(f3)
    except ImportError:
        L += ["", "(matplotlib not installed: figures skipped)"]
    if figs:
        L += ["", "## Figures", ""] + [f"![{f.stem}](../../../visualizations/{f.name})" for f in figs]

    out = METRICS / a.experiment / a.tag
    (out / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"variants": summ, "comparisons": comps}, indent=1), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

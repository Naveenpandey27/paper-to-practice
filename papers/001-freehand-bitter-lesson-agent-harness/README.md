# 001 · Freehand: The Bitter Lesson Comes to Agent Harnesses

> Zeng et al., Microsoft Research et al., **arXiv:2612.02442** (Dec 2026) · official code `github.com/microsoft/FreeHand`
>
> *"Give the model a shell, its own memory, and a meter — and let it decide everything else."*

**Status:** harness implemented and tested offline ✅ · task suite validated ✅ · API experiments ⏳ pending credentials + budget

| # | Part | Read |
|---|---|---|
| 1 | **Research problem.** Mainstream agent harnesses fix strategy, execution and memory decisions before the model sees the task. Does that still help frontier models? | [notes/paper-summary.md](notes/paper-summary.md) |
| 2 | **Core idea.** Hand those decisions back, together with the levers to make them: one bash tool with model-set timeouts, the conversation as an editable file, and a cost/context meter. | [notes/core-concepts.md](notes/core-concepts.md) |
| 3 | **Architecture.** The ReAct loop unchanged; `transcript.json` + footer + `bash(command, timeout_s?)`. Plus a Claude-specific wrinkle: editing history invalidates thinking blocks. | [notes/architecture.md](notes/architecture.md) |
| 4 | **Mathematics.** When a preset pays, cost accounting, when pruning context pays (break-even Δ·(T−k) ≫ 24·S on Opus 5.5), paired task-level statistics. | [notes/mathematics.md](notes/mathematics.md) |
| 5 | **Implementation.** `freehand` Python package: loop, sandbox (Docker), tools, transcript protocol, meter, 4 ablation variants; 14 offline tests. | [implementation/](implementation/README.md) |
| 6 | **Experiments.** 8 containerised, auto-verified tasks; experiment-01 (A1/A2: timeouts, prescriptive prompt + tools), experiment-02 (A3: self-management vs auto-compaction). | [experiments/](experiments/README.md) |
| 7 | **Comparison.** Our numbers vs the paper's §5.2 / Table 6 ablations. | [results/comparison.md](results/comparison.md) |
| 8 | **Limitations.** What worked, what didn't, what we'd change. | [results/observations.md](results/observations.md) |
| 9 | **GitHub.** This folder. | — |

## Write-up

A plain-English, Medium-style article covering the whole project: [article/medium-article.md](article/medium-article.md)
(images in `article/images/`, regenerate with `python article/make_images.py`).

## Quick start

```bash
pip install -r ../../requirements.txt
cd implementation && python -m pytest -q            # offline: scripted model, local + Docker sandbox
cd ../experiments
python run.py experiment-01 --mode smoke            # reference solutions through the real pipeline (free)
python run.py experiment-01 --estimate              # how many API runs, rough cost
ant auth login                                      # or set ANTHROPIC_API_KEY
python run.py experiment-01 --mode api --budget 40  # paid runs, hard budget stop
python analyze.py experiment-01                     # tables, paired stats, figures
```

The paper PDF isn't redistributed here; get it from arXiv (2612.02442).

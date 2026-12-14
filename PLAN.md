# Plan — paper-to-practice

> Positioning (guiding principle, not public copy): don't be someone who *reads* AI papers —
> be someone who **understands research, implements it, experiments with it, and documents
> what actually happens**. Every paper in this repo should end with numbers we produced
> ourselves and an honest account of where they agree or disagree with the paper.

## Per-paper structure (the 9 parts)

| # | Part | Where it lives |
|---|------|----------------|
| 1 | Research problem — what was the paper trying to solve? | `notes/paper-summary.md` |
| 2 | Core idea — the approach in plain language | `notes/core-concepts.md` |
| 3 | Architecture — components and how they work together | `notes/architecture.md` (+ diagram) |
| 4 | Mathematics — only the equations that matter | `notes/mathematics.md` |
| 5 | Implementation — Python, relevant frameworks | `implementation/` |
| 6 | Experiments — run it, show the results | `experiments/` → `results/metrics/`, `results/visualizations/` |
| 7 | Comparison — ours vs. the paper's reported numbers | `results/comparison.md` |
| 8 | Limitations — what worked, what didn't, what to improve | `results/observations.md` |
| 9 | GitHub — publish the complete implementation | repo root (push only after review) |

The paper's `README.md` is the entry point: one short section per part, linking to the files above.

## Revisions to the original plan (and why)

1. **Define "reproduction" honestly up front.** The paper evaluates GPT-6-astra / Claude Opus 5.5 /
   Gemini 4 Carbon on five large benchmarks (191 rounds, thousands of dollars). We can't redo that.
   We reproduce the *mechanism* and the *controlled ablations* (paper §5.2, Fig. 4, Table 6) on a small,
   self-built task suite, and say clearly that absolute scores are not comparable — only directions
   and ratios (Δscore, cost ratio, token ratio, polling counts) are.
2. **Implement from the paper, then cross-check.** The official code is at
   `github.com/microsoft/FreeHand`. We build our own harness from the paper's spec (Appendix B) first,
   then diff behaviour against the official one and record differences in `references/references.md`.
3. **Do not commit the paper PDF.** arXiv redistribution rights are unclear; link to
   arXiv:2612.02442 instead. `paper.pdf` is kept locally and gitignored.
4. **Sandbox is mandatory.** Freehand gives a model an unrestricted shell. All experiment runs execute
   inside a throwaway Docker container (`python:3.12-slim`), never on the host. A local-shell backend
   exists only for unit tests with a scripted (fake) model.
5. **Offline-testable implementation.** A scripted fake model drives the loop in tests, so the harness
   (timeouts, transcript editing, status footer, compaction, metering) is verified with zero API spend.
6. **A platform-specific finding to document:** on Claude Opus 5.5, thinking blocks are bound to an
   unedited conversation prefix. Freehand's core feature — the model editing its own transcript — breaks
   that binding. Our harness sends `thinking.block_binding.prefix_mismatch_behavior = "drop_block"` and
   logs every dropped block, so we can measure the hidden cost of self-editing (lost reasoning + cache
   rebuild). The paper doesn't discuss this; it goes in Comparison/Limitations.
7. **Concrete experiment design** (replaces the empty `experiment-01/02` folders):
   - **experiment-01 — Strategy & execution (A1/A2).** Freehand vs. `fixed-timeout` (bash-only, 30 s
     hard timeout, no `timeout_s`; ≈ mini-swe-agent) vs. `prescriptive` (long rule-based prompt + 6
     specialised tools; ≈ "+Codex Prompt+Tools"). Paper prediction: Freehand ≥ score, lower cost; the
     fixed timeout causes polling on long-running tasks.
   - **experiment-02 — Memory (A3).** Freehand vs. `no-self-management` (no transcript file, no meter,
     threshold auto-compaction). Paper prediction: same score, higher cost on long-horizon tasks.
   - **experiment-03 (optional, needs approval) — crutch → cage.** Repeat 01 with Claude Sonnet 5.5,
     the paper's own lower-tier model (Fig. 5). Prediction: the prescriptive harness helps the weaker model.
8. **Task suite.** ~8 small, verifiable, containerised tasks that each stress one mechanism: long-running
   job (timeouts/polling), needle-in-large-file (selective reading), bug fix with tests, data transform,
   multi-stage pipeline with bulky logs (context management), etc. Each has an automatic verifier → score ∈ [0,1].
9. **Statistics, sized to our N.** Report mean ± SD over rounds and a paired task-level bootstrap CI
   (the paper's method, Appendix G.1). With ~8 tasks we will *not* claim significance; we say so.
10. **Budget gate.** Cost is metered per turn at list prices (Opus 5.5: $4 in / $0.20 cache read /
    $5 cache write / $20 out per MTok). A dry-run estimate is produced first; paid runs start only after
    explicit approval of a budget.
11. **Build paper 001 end-to-end before the generic scaffolding.** `resources/` and `assets/` are
    created now as stubs but filled once there is real experience to write down.
12. **Reproducibility.** Pinned `requirements.txt`, configs in YAML/JSON, every run writes
    `run.json` (config, model, versions, per-turn usage, cost, timings) to `results/metrics/`.

## Repository layout

```
paper-to-practice/            (local folder: paper-to-code/)
├── README.md  LICENSE  .gitignore  requirements.txt  PLAN.md
├── papers/
│   └── 001-freehand-bitter-lesson-agent-harness/
│       ├── README.md                  ← 9-part entry point
│       ├── paper.pdf                  ← local only (gitignored)
│       ├── notes/  paper-summary.md  core-concepts.md  architecture.md  mathematics.md
│       ├── implementation/
│       │   ├── README.md
│       │   ├── src/freehand/          ← harness package (loop, bash tool, transcript, meter, variants)
│       │   ├── configs/               ← variant + experiment configs
│       │   └── tests/                 ← offline tests with a scripted model
│       ├── experiments/
│       │   ├── README.md  tasks/      ← task suite + verifiers
│       │   ├── experiment-01/         ← A1/A2 ablation
│       │   └── experiment-02/         ← A3 ablation
│       ├── results/  metrics/  visualizations/  comparison.md  observations.md
│       └── references/references.md
├── resources/  useful-references.md  research-paper-reading-guide.md  implementation-guidelines.md
└── assets/  diagrams/  images/
```

## Status

- [x] Read paper, revise plan
- [x] Notes (parts 1–4)
- [x] Harness implementation + offline tests (part 5): 14 tests pass (local + Docker)
- [x] Task suite + verifiers (reference = 1.0, no-op = 0), runner (smoke/estimate/api + budget stop), analysis + figures
- [ ] Pilot: 1 round of `freehand` on 8 tasks to calibrate cost/run (first real API calls; AnthropicClient untested live)
- [ ] Cross-check against github.com/microsoft/FreeHand
- [ ] **Needs user:** Anthropic credentials (`ant auth login` or `ANTHROPIC_API_KEY`) + budget approval
- [ ] Run experiments 01/02 (part 6), comparison (7), limitations (8)
- [ ] **Needs user:** approve GitHub publish (part 9)

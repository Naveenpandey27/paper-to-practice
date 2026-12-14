# 6 · Experiments

We can't rerun the paper's benchmarks (5 suites, 191 rounds, three frontier models). We reproduce its **controlled
ablations** (§5.2, Fig. 4, Table 6): the same loop, one axis changed at a time, on a small task suite built to
exercise each mechanism. Absolute scores are not comparable to the paper; **directions and ratios are**.

## Task suite (`tasks/`)

Each task: `task.md` (the prompt), optional `files/` + `setup.py` (deterministic data), a hidden `verify.py` copied in
only *after* the agent finishes, and `solution.sh` (a reference used by smoke tests).

| Task | What it stresses | Paper analogue | No-op score |
|---|---|---|---|
| `long-job` | a ~100 s CPU-bound job: wait vs poll; 30 s/120 s cutoffs force backgrounding | ctr-optimization (334 polls), Fig. 7c | 0 |
| `staged-pipeline` | 8 sequential stages, ~2.5K log lines each: context growth, long horizon | microarch-modeling, Fig. 6b | 0 |
| `log-needle` | 450K-line log: selective querying vs reading everything | sec_10k_financial_parsing, Fig. 7b | 0 |
| `csv-report` | data aggregation with a dirty-data trap | AutomationBench-style workflow | 0 |
| `sqlite-questions` | SQL analytics over 4 tables | ALE-style analysis | 0 |
| `fix-bugs` | 4 bugs, visible + hidden tests | TB4 / SWE-style | 0.3 (3/10 hidden tests already pass) |
| `wordfreq-cli` | build a CLI from a spec, hidden tests | TB4-style | 0 |
| `perf-optimize` | make two O(n²) functions fast without changing behaviour | TB-style optimisation | 0 |

Validation done: reference solutions score 1.00 on every task (2 rounds, fresh containers); an untouched workspace
scores 0 (fix-bugs 0.3, as noted). The no-op check caught two verifier bugs, both fixed: an unbounded benchmark that
would hang for 15 min, and a "missing file → exit 2" check that Python satisfied by itself.

## Experiments

| | Variants | Question | Paper's answer |
|---|---|---|---|
| [experiment-01](experiment-01/config.json) | `freehand`, `fixed-timeout`, `prescriptive` | Does handing back strategy (A1) and execution timing (A2) help? | Yes: prescriptive prompt+tools −2.5 to −3.8 pp at +53–68 % cost; fixed 30 s timeout −3.5 pp at +35 % cost (mini-swe-agent) |
| [experiment-02](experiment-02/config.json) | `freehand`, `no-self-management` | Does self-managed memory (A3) save cost without hurting accuracy? | Yes: same accuracy, +7 % (TB4) / +19 % (ALE) cost without it |
| experiment-03 (optional) | experiment-01 on `claude-sonnet-5-5` | Crutch → cage: do presets help the weaker model? | Yes: on TB4 Claude Code beats Freehand by 6.7 pp on Sonnet 5.5 |

Model: `claude-opus-5-5`, effort `high`. 8 tasks × 2 rounds per variant (more rounds if budget allows).

## Running

```bash
python run.py experiment-01 --mode smoke --rounds 1     # free: scripted reference solutions through every variant
python run.py experiment-01 --estimate
python run.py experiment-01 --mode api --budget 40 --workers 3
python analyze.py experiment-01                         # → results/metrics/experiment-01/<model>/summary.md
```

Results are resumable (existing `round-k.json` files are skipped). Each run stores its config, per-turn usage/cost/
context, every tool call (command, timeout chosen, duration, timed out?), transcript edits, dropped thinking blocks
and the verifier's verdict; full message histories go to `.messages.json.gz`.

**Smoke-test sanity check:** with a scripted "run it and wait" strategy, `fixed-timeout` fails `long-job` and
`staged-pipeline`, and `prescriptive` (120 s) fails `long-job`. The real-model question is whether Opus 5.5 recovers
(background + poll) and what that costs.

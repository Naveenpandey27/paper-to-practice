# 7 · Comparison with the paper

> **Status: pending API runs.** The left side is what the paper reports; the right side fills in from
> `results/metrics/<experiment>/claude-opus-5-5/summary.md` once the experiments run.

Our scale differs (8 small tasks vs 63–600 benchmark tasks), so we compare **direction and ratio**, not absolute score.

## experiment-01: strategy & execution (A1/A2)

| Claim (paper) | Paper value | Ours | Agrees? |
|---|---|---|---|
| Prescriptive prompt + specialised tools lower accuracy | −3.8 pp (ALE), −2.5 pp (TB4), GPT-6-astra | — | — |
| …and inflate cost | ×1.68 (ALE), ×1.54 (TB4) | — | — |
| …and inflate input tokens | 0.59M→1.33M (ALE), 0.99M→2.11M (TB4) | — | — |
| Fixed 30 s timeout (mini-swe-agent) costs more | −3.5 pp, ×1.35 cost (TB4) | — | — |
| A fixed timeout turns waits into polling | 334 polls vs 1 wait (ctr-optimization) | — (see `long-job`: tool calls, timeouts) | — |
| Model sets workload-matched timeouts | up to 24 min in one call | — (`max_requested_timeout_s`) | — |

## experiment-02: memory (A3)

| Claim (paper) | Paper value | Ours | Agrees? |
|---|---|---|---|
| Self-management doesn't change accuracy | 67.5 vs 67.7 (ALE), 57.1 vs 56.8 (TB4) | — | — |
| Without it, cost rises | +19 % (ALE), +7 % (TB4) | — | — |
| Without it, cumulative input rises | +56 % (ALE), +41 % (TB4) | — | — |
| Editing is horizon-adaptive (no rule) | 0.2 % of short tasks edited, ~60 % of long | — (`tasks w/ edits %` by task) | — |
| Sawtooth context on long tasks | peak 48.7K vs 241.6K (Fig. 6b) | — (context figure, `staged-pipeline`) | — |

## Not in the paper: cost of editing on Claude

| Measure | Ours |
|---|---|
| Thinking blocks dropped per run because of transcript edits | — |
| Runs with ≥1 dropped block | — |

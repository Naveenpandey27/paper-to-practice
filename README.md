# paper-to-practice

Implementing AI and Machine Learning research papers from theory to practice. Exploring architectures, reproducing experiments, building working implementations, and documenting practical insights.

Reading a paper tells you what the authors found. Implementing it tells you what they left out.

This repo turns AI research papers into working code, runs controlled experiments on them, and writes down what
actually happened, including where results disagree with the paper.

Every paper gets the same nine parts: **problem → core idea → architecture → mathematics → implementation →
experiments → comparison with the paper → limitations → code**.

## Papers

| # | Paper | Implementation | Status |
|---|---|---|---|
| 001 | [Freehand: The Bitter Lesson Comes to Agent Harnesses](papers/001-freehand-bitter-lesson-agent-harness/) (Zeng et al., 2026) | A minimal agent harness (bash + self-edited transcript + cost meter) and controlled ablations against fixed timeouts, prescriptive prompts/tools, and threshold compaction | Implementation ✅ · experiments ⏳ |

## Layout

```
papers/NNN-<slug>/
  notes/            1–4: problem, core idea, architecture, mathematics
  implementation/   5: source, configs, tests
  experiments/      6: tasks, experiment configs, runner, analysis
  results/          7–8: metrics, figures, comparison.md, observations.md
  references/
resources/          reading and implementation guides
```

## Principles

- **Implement from the paper first**, then compare with the authors' code.
- **Offline-testable:** every implementation runs its tests without paid API calls.
- **Sandboxed:** anything that gives a model a shell runs in a throwaway container.
- **Honest scale:** small reproductions report directions, ratios and confidence intervals, not borrowed headlines.

Papers are linked, not redistributed. Code is MIT-licensed.

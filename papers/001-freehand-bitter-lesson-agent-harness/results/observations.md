# 8 · Observations & limitations

Running log of what happened. Experiment findings are added after the API runs.

## Implementation findings (so far)

1. **Freehand collides with thinking-block binding on Claude Opus 5.5.** Each thinking block is bound to the exact
   prefix it was produced in. When the model edits an earlier turn in `transcript.json`, every later thinking block
   becomes invalid, and by default the request can fail with a 400. We opt into `drop_block` and count drops. So on
   this platform an edit costs more than the paper's "partial cache rebuild": the model also loses its earlier
   reasoning from the edit point onward. The paper evaluated Opus 5.5 too but doesn't discuss this. Either their
   harness strips thinking, or it ran under an enforcement mode that didn't apply. Worth checking against the
   official code.
2. **The paper's "malformed → revert" needs a definition.** We had to specify what an acceptable edit is (the
   currently-running tool call must stay last; every `tool_use` must keep its `tool_result`), and what happens when
   the API rejects an edit that looked valid (roll back to the pre-edit history and tell the model).
3. **Timeouts must kill inside the sandbox.** Killing `docker exec` on the host leaves the process running in the
   container. We wrap commands in `timeout -s KILL` inside the container. On Windows hosts, `bash` on `PATH` is the
   WSL launcher, so the local test sandbox locates Git Bash explicitly.
4. **A no-op agent run is the cheapest verifier test.** Reference solutions all scored 1.0, which looked fine. Only
   running verifiers on an *untouched* workspace exposed two bugs: a benchmark that would hang 15 minutes on
   unoptimised code, and a check that Python's own "file not found" exit code satisfied.
5. **Fixed timeouts bite exactly where the paper says.** In the free smoke run, a "run and wait" strategy fails
   `long-job` under both 30 s and 120 s cutoffs, and `staged-pipeline` under 30 s. A real model can work around this by
   backgrounding and polling. Whether it does, and at what cost in turns and tokens, is what experiment-01 measures.

## Limitations of this reproduction (by design)

- **Scale.** 8 tasks × 2 rounds per arm can't resolve the paper's 2–6 pp effects; the paper itself needs N ≥ 105 for
  per-setting significance. We report paired task-level CIs and treat p-values as descriptive.
- **One model family.** Claude Opus 5.5 only (plus optional Sonnet 5.5 for crutch→cage). No GPT-6-astra / Gemini.
- **Baselines are stand-ins.** `prescriptive` is our own rule set, not Codex's prompt; `fixed-timeout` isolates the
  timeout only (mini-swe-agent also adds a six-step template and output elision).
- **Compaction threshold is synthetic.** 90 % of a nominal 128K window, so compaction can trigger at all on small tasks.
- **Task design bias.** Tasks were written by us knowing the hypothesis. Some (`long-job`, `staged-pipeline`) are built to
  expose the mechanisms, so the suite over-represents the situations where Freehand should win. The per-task table
  separates those from the neutral tasks.

## Open items

- [ ] Diff our behaviour against the official implementation (`github.com/microsoft/FreeHand`): transcript validation,
      thinking handling, footer timing.
- [ ] Image-in-transcript path (vision without a vision tool) is implemented by the protocol but untested by any task.

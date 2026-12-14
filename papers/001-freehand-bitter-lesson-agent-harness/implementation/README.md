# 5 · Implementation

A from-the-paper reimplementation of Freehand (spec: Appendix B) in ~900 lines of Python, on the Claude Messages API.

```
src/freehand/
├── agent.py       the loop: request → (done | write transcript → run tools → adopt edits → results + footer)
├── prompts.py     Freehand's ~200-word prompt (verbatim), the no-self-management prompt, our prescriptive prompt
├── tools.py       bash(command, timeout_s?) + the prescriptive variant's read/write/edit/list/search tools
├── sandbox.py     DockerSandbox (experiments) and LocalSandbox (tests); in-container `timeout -s KILL`
├── transcript.py  transcript.json write / change detection / validation
├── meter.py       usage → cost at list prices; the one-line status footer
├── model.py       AnthropicClient (streaming, adaptive thinking, drop_block binding) and ScriptedClient (tests)
└── config.py      HarnessConfig and the 4 variants; pricing table
tests/test_agent.py  14 tests: tool surface, timeouts, transcript pruning/rejection/revert, compaction, budgets, Docker
```

## Run one task

```bash
pip install -e .            # or: pip install -r ../../../requirements.txt
ant auth login              # or set ANTHROPIC_API_KEY
python -m freehand "Write a script that prints the 20th Fibonacci number and run it" --variant freehand --max-cost 1
```

Every run happens in a fresh `python:3.12-slim` container (`--cpus 2 --memory 4g`). Never point a real model at
`LocalSandbox`: it is the host shell.

## Decisions we had to make (paper underspecified or platform-specific)

| Topic | Choice | Why |
|---|---|---|
| Model API settings | `claude-opus-5-5`, adaptive thinking, `effort: high`, streaming, `max_tokens` 64K, automatic prompt caching | Paper runs all models at high effort; caching matters for the cost claims |
| Thinking blocks vs transcript edits | `prefix_mismatch_behavior: "drop_block"` + log `input_transformations` | Opus 5.5 binds thinking to the unedited prefix; Freehand's edits would otherwise 400 |
| Refusal fallback | `fallbacks: "default"` on; runs that used a fallback are flagged (`fallback_turns`) | A fallback switches models mid-run, so analysis can exclude those runs |
| Edit validation | must keep the pending `tool_use` turn last; every `tool_use` answered | Paper only says "malformed → revert"; these are the conditions the next request needs |
| Output size | 400K-char safety cap per tool output | Paper sets none; a cap is a boundary, chosen far above normal use |
| Compaction baseline | Simple compaction (summary replaces history) at 90 % of a **nominal 128K** window | 90 % of 1M never triggers on small tasks; the threshold is a documented knob |
| Prescriptive prompt/tools | Our own rule set (workflow, tool priority, read-before-edit, 120 s cutoff) | Copying a vendor's prompt isn't needed to test the mechanism |

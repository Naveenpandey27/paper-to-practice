# 2 · The core idea, in plain language

> **Give the model a shell, its own memory, and a meter — and let it decide everything else.**

Deleting presets alone isn't enough. A model with only a shell, but still stuck with a fixed timeout and a history that
only grows, and with no idea what it has spent, *can't* make the decisions you just handed back. So each returned
decision comes with **the lever needed to make it**:

| Decision returned to the model | Lever Freehand gives it |
|---|---|
| How to approach the task (A1) | A ~200-word prompt that **describes the runtime** and prescribes nothing: "Nothing else is decided for you." |
| How to act, how long to wait (A2) | **One tool:** `bash(command, timeout_s?)`. Turing-complete, and the model sets each command's timeout (1 s – 24 h). |
| What to remember (A3) | **Memory as a file:** the live conversation is `transcript.json` in the sandbox, in the provider's native message format. The model edits it with the same shell. |
| When progress is worth its cost | **A meter:** after every turn, one line with turn #, context size, tokens, $ cost, elapsed time. Information only, no rules. |

What stays with the host are **boundaries**: sandboxing, permissions, total budgets. They limit *what* an agent may do,
not *how* it should solve the task.

## Five ideas worth internalising

1. **Presets are decisions made with less information.** A preset pays off only while the errors it prevents outweigh
   the good adjustments it blocks (plus its token overhead on every turn). Better models make better in-task decisions,
   so the balance shifts against presets.
2. **"Minimal" is not the point. Control is.** mini-swe-agent also exposes only bash, but it fixes a six-step template
   and a 30 s timeout. It trails Freehand by 3.5 pp at 35 % higher cost. Fewer tools alone don't explain the gain.
3. **One general mechanism replaces many special ones.** Because the transcript is in the native API format, the model
   can base64-encode a screenshot into its own context and *see* it next turn: vision without a vision tool. File
   readers, image viewers, compactors, memory tools and GUI toolkits all collapse into "bash + editable transcript".
4. **Memory management becomes horizon-adaptive on its own.** No rule says when to prune, yet models edited context on
   0.2 % of short AutomationBench tasks, ~60 % of multi-hour TB-Science tasks and ~85 % of GUI tasks (Fig. 6a). They
   prune at subtask boundaries (sawtooth context, Fig. 6b).
5. **Crutch → cage.** The same presets that help GPT-6 Sol / Sonnet 5.5 / DeepSeek Flash hurt their frontier siblings.
   How much harness a model needs is a function of the model.

## Where the gains come from (paper's ablations, §5.2)

- **Accuracy:** from removing prescriptive prompts and specialised tools (A1 + A2). Re-adding Codex's prompt + tools inside
  the Freehand loop: −3.8 pp on ALE, −2.5 pp on TB4, +53–68 % cost.
- **Cost:** mostly from leaner turns and no tool-schema prefix (A1/A2); **self-management (A3) adds further savings on long
  tasks** (+19 % / +7 % cost when replaced by 90 % auto-compaction, with no change in accuracy).
- **Behaviour:** task-specific scripts instead of chains of tool calls; *waiting* instead of polling; pruning at subtask boundaries.

## What we test here

The two controlled ablations, at small scale, with Claude Opus 5.5: removing timing control (A2), adding a prescriptive
prompt + tool suite (A1/A2), and replacing self-management with threshold compaction (A3). See `../experiments/`.

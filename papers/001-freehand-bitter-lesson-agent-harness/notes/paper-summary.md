# 1 · The research problem

**Paper:** Zeng, Zhao, Tian, Yang, Dai, Liu, Qiu, Zhuang, Zhu, Luo — *Freehand: The Bitter Lesson Comes to Agent Harnesses*
(Microsoft Research / XJTU / ZJU / Fudan), arXiv:2612.02442, December 2026.
Official code: `github.com/microsoft/FreeHand` · project page: `microsoft.github.io/FreeHand`.

## What is a harness?

An LLM agent = **model + harness**. The harness is the loop around the model: it assembles the context, calls the
model, executes the actions the model asks for, and appends what it observes (the ReAct observe → reason → act loop).

## The problem the paper points at

Production harnesses (Codex, Claude Code, Gemini CLI, OpenCode, Pi, DeepSeek Harness…) have grown *heavy*.
The authors audited eight of them (Table 1) and found they make three kinds of decisions on the model's behalf,
**before the model has seen the task**:

| Axis | What the harness fixes in advance | Examples from the audit |
|---|---|---|
| **A1 Strategy** | *how to approach the task* | 3–4K-word prompts, mandated "Research → Strategy → Execution" lifecycles, read-before-edit rules, recurring runtime reminders |
| **A2 Execution** | *how to act and how long to wait* | 10–34 specialised tools (`read`, `apply_patch`, GUI clicks…), fixed command timeouts (30 s, 120 s) |
| **A3 Memory** | *what to remember* | append-only history + auto-summarisation at a fixed threshold (e.g. 90 % of the window) |

Each preset encodes a real lesson learned on weaker models. But a preset is fixed up front, while the model decides
with evidence the task produces (an error message, a test result, how long a job will run). The paper's claim is that
for frontier models the balance has flipped:

> **Hypothesis.** For frontier models, the decisions a harness fixes in advance — how to approach a task, how to act,
> and what to remember — cost more than they save; leaving these decisions to the model improves both performance and cost.

A concrete example from the paper: with a 30 s command timeout, one Terminal-Bench 4 run turned a single long wait
into **334 polling calls** at more than 10× the cost of an agent that set its own timeout. Same budget; the only
difference is *who decides how long a command deserves*.

The framing borrows Sutton's *Bitter Lesson*: hand-built knowledge helps at first and is later outgrown by general
methods. Here, the "general method" is the model's own judgment at run time. **Crutch for weak models, cage for strong ones.**

## Headline results (as reported)

Setting: GPT-6-astra, Claude Opus 5.5 (five benchmarks each) + Gemini 4 Carbon (Terminal-Bench 4) = 11 settings, high
reasoning effort, 191 evaluation rounds.

- Beats each model's **first-party harness in all 11 settings**: **+5.1 pp** mean score at **49 % lower cost** per task.
- Beats OpenCode (+6.4 pp), Pi (+3.9 pp), DeepSeek Harness (+5.8 pp) and the bash-only mini-swe-agent (+3.5 pp, −26 % cost).
- Fastest on average (31.7 min vs 32.0–36.5 min normalised); a same-machine lockstep rerun has the others 17–62 % slower.
- **Reversal on weaker models:** on GPT-6 Sol, Claude Sonnet 5.5 and DeepSeek V4.1 Flash, the first-party harness wins
  by 5.1–6.7 pp (Fig. 5). The difference-in-differences interaction is significant (Claude family +13.7 pp, p < 0.001).

## Why it matters for practitioners

If it holds, the trend in harness engineering (more tools, longer prompts, more middleware) is pointed the wrong
way for frontier models, and *how much harness a model needs* becomes a measurable property of the model.
That's what this repo tests at small scale.

# 3 · Architecture

Freehand adds **no new component** to the agent loop. It changes *who makes the decisions* inside it.

```mermaid
flowchart LR
    subgraph Host["Harness (host)"]
        P["System prompt<br/>~200 words, descriptive"]
        L(("loop"))
        M["Meter<br/>turn · context · tokens · $ · time"]
        V{"transcript.json<br/>changed?"}
    end
    subgraph Box["Sandbox (container)"]
        B["bash -lc &lt;command&gt;<br/>timeout_s chosen by model"]
        T[("transcript.json<br/>native message format")]
        W[("/workspace")]
    end
    API["Model API"]

    P --> L
    L -- "system + [bash] + messages" --> API
    API -- "reply: text / tool_use" --> L
    L -- "no tool call → done" --> X["final report"]
    L -- "1 · write messages" --> T
    L -- "2 · run tool calls" --> B
    B <--> W
    B -- "model may edit" --> T
    T --> V
    V -- "valid edit → adopt" --> L
    V -- "malformed → keep old + tell model" --> L
    M -- "3 · append footer to tool results" --> L
```

## Components

| Component | Paper (Appendix B) | This repo |
|---|---|---|
| **Prompt** | Verbatim ~200-word runtime description; same for every model and benchmark | [`prompts.py`](../implementation/src/freehand/prompts.py) (`FREEHAND_PROMPT`, quoted) |
| **Tool** | `bash(command, timeout_s?)`, default 120 s, range 1–86,400 s, `bash -lc` in the task dir; combined stdout/stderr + exit code | [`tools.py`](../implementation/src/freehand/tools.py), [`sandbox.py`](../implementation/src/freehand/sandbox.py) (kill happens inside the container via `timeout -s KILL`) |
| **Termination** | Reply without a tool call ends the task | [`agent.py`](../implementation/src/freehand/agent.py) |
| **Transcript** | `$FREEHAND_SESSION/transcript.json` (default `/freehand`), written after each turn; if changed after the next bash call, adopted; reverted with an error if malformed or API-rejected | [`transcript.py`](../implementation/src/freehand/transcript.py) + revert logic in `agent.py` |
| **Meter** | `[harness] turn <t> \| context <c> tokens \| total in <i> (cached <k>) out <o> \| $<d> \| <m> min elapsed` | [`meter.py`](../implementation/src/freehand/meter.py) |
| **Boundaries** | Containers/VMs, total budgets | Docker per run; `max_turns`, `max_cost_usd`, `max_wall_s` |

## One loop iteration (turn *t*)

1. Send `system`, `tools=[bash]`, `messages` → receive the assistant turn; meter its usage.
2. No `tool_use` → stop; the reply is the final report.
3. Serialise `messages` (including this assistant turn) to `transcript.json`.
4. Execute each `bash` call with the model's `timeout_s`.
5. Re-read `transcript.json`. If it changed: validate it, adopt it if valid, otherwise keep the old history and add a note.
6. Append one user message: all `tool_result` blocks + the footer line. Go to 1.

## Validation rules we added (the paper only says "malformed → revert")

An edited transcript is adopted only if: it's a non-empty JSON array of `{role, content}` messages; the first message is
`user`; the **last message is still the assistant turn whose tool calls are running**, with the same `tool_use` ids (so the
results we are about to append have somewhere to go); and every earlier `tool_use` is answered by a `tool_result` in the
next message. If the API still rejects the edited history (e.g. a malformed image block), we roll back to the pre-edit
history and tell the model.

## Platform detail the paper doesn't discuss: thinking blocks are bound to the prefix

On Claude Opus 5.5, each `thinking` block's signature binds it to the exact conversation prefix it was produced in.
Freehand's core feature, the model rewriting earlier turns, breaks that binding for every later thinking block.
We send `thinking.block_binding.prefix_mismatch_behavior = "drop_block"` (beta `thinking-binding-controls-2026-08-01`),
so the API **drops** invalidated blocks instead of returning 400, and we count every drop (`thinking_dropped`).
An edit therefore costs two things on this platform: (a) the paper's "partial cache rebuild", and (b) the model losing
its earlier reasoning from that point on. Our experiments measure (b).

## The ablation variants (same loop, one axis changed)

| Variant | A1 prompt | A2 tools / timeout | A3 memory |
|---|---|---|---|
| `freehand` | descriptive | bash, model-set timeout | transcript.json + meter |
| `fixed-timeout` | descriptive | bash, **30 s hard cutoff, no `timeout_s`** | transcript.json + meter |
| `prescriptive` | **rule-heavy workflow prompt** | **read/write/edit/list/search + bash (120 s)**, read-before-edit enforced | transcript.json (no meter) |
| `no-self-management` | descriptive minus memory text | bash, model-set timeout | **no file, no meter, auto-compaction at 90 % of a 128K budget** |

Configs: [`config.py`](../implementation/src/freehand/config.py).

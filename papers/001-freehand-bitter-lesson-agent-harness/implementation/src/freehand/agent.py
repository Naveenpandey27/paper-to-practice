"""The Freehand loop: observe -> reason -> act, with decisions left to the model.

What the harness does each turn:
  1. send system prompt + tools + messages; meter the usage
  2. if the reply has no tool call -> the task is over (the reply is the final report)
  3. [self-management] write transcript.json
  4. run the tool calls in the sandbox
  5. [self-management] adopt the model's edited transcript if it changed and is valid
  6. append tool results (+ status footer) and loop

Everything else - workflow, timeouts, what to remember - is the model's call. The only things the
harness enforces are boundaries: turn/cost/wall-clock budgets and the sandbox.
"""

from __future__ import annotations

import copy
import json
import time
from dataclasses import dataclass, field

from .config import HarnessConfig, pricing_for
from .meter import Meter
from .model import ModelClient, ModelResponse
from .prompts import NO_SELF_MANAGEMENT_PROMPT, PRESCRIPTIVE_PROMPT, freehand_prompt
from .sandbox import Sandbox
from .tools import ToolExecutor, tool_schemas
from .transcript import TranscriptStore, count_blocks, validate

COMPACTION_REQUEST = (
    "Your context is about to be compacted. Write a summary that will replace the conversation so far. "
    "Include: the task, what has been done, key findings and values, files created or changed, the current "
    "state, and the exact next steps. Do not call tools."
)


def system_prompt(cfg: HarnessConfig) -> str:
    if cfg.prompt == "freehand":
        return freehand_prompt(cfg.transcript_path)
    if cfg.prompt == "no-self-management":
        return NO_SELF_MANAGEMENT_PROMPT
    if cfg.prompt == "prescriptive":
        return PRESCRIPTIVE_PROMPT
    raise ValueError(f"unknown prompt {cfg.prompt!r}")


@dataclass
class RunResult:
    status: str  # completed | max_turns | budget | wall_clock | refusal | max_tokens | error
    final_text: str
    turns: list[dict] = field(default_factory=list)
    totals: dict = field(default_factory=dict)
    error: str | None = None
    messages: list[dict] = field(default_factory=list)

    def to_dict(self, include_messages: bool = False) -> dict:
        d = {"status": self.status, "final_text": self.final_text, "totals": self.totals,
             "error": self.error, "turns": self.turns}
        if include_messages:
            d["messages"] = self.messages
        return d


class Agent:
    def __init__(self, cfg: HarnessConfig, client: ModelClient, sandbox: Sandbox):
        # paths inside the sandbox are owned by the sandbox
        self.cfg = cfg.with_(workdir=sandbox.workdir, session_dir=sandbox.session_dir)
        self.client = client
        self.sb = sandbox
        self.tools = tool_schemas(self.cfg)
        self.system = system_prompt(self.cfg)
        self.executor = ToolExecutor(self.cfg, sandbox)
        self.meter = Meter(pricing_for(getattr(client, "model", cfg.model)))
        self.store = TranscriptStore(sandbox, self.cfg.transcript_path) if self.cfg.self_management else None

    # ------------------------------------------------------------------------------
    def run(self, task: str) -> RunResult:
        cfg = self.cfg
        messages: list[dict] = [{"role": "user", "content": task}]
        turns: list[dict] = []
        start = time.monotonic()
        counters = {"edits_adopted": 0, "edits_rejected": 0, "edit_reverts_after_api_error": 0,
                    "thinking_dropped": 0, "compactions": 0, "fallback_turns": 0, "tool_calls": 0,
                    "timeouts": 0, "tool_errors": 0}
        last_good: list[dict] | None = None  # messages before the most recent adopted edit
        status, final_text, error = "completed", "", None

        while True:
            if len(turns) >= cfg.max_turns:
                status = "max_turns"
                break
            if self.meter.cost >= cfg.max_cost_usd:
                status = "budget"
                break
            if time.monotonic() - start >= cfg.max_wall_s:
                status = "wall_clock"
                break

            try:
                resp = self.client.create(system=self.system, tools=self.tools, messages=messages)
            except Exception as e:  # an adopted edit can make the request invalid -> revert once
                if last_good is not None and _is_bad_request(e):
                    counters["edit_reverts_after_api_error"] += 1
                    messages = last_good
                    last_good = None
                    _append_note(messages, f"[harness] Your last transcript edit was rejected by the API and "
                                           f"has been reverted: {str(e)[:500]}")
                    continue
                status, error = "error", f"{type(e).__name__}: {e}"
                break
            last_good = None
            self.meter.add_turn(resp.usage)
            dropped = sum(1 for t in resp.input_transformations if t.get("type") == "thinking_dropped")
            counters["thinking_dropped"] += dropped
            counters["fallback_turns"] += int(resp.fallback)

            assistant = {"role": "assistant", "content": resp.content}
            messages.append(assistant)
            tool_uses = [b for b in resp.content if b.get("type") == "tool_use"]
            turn = {"turn": len(turns) + 1, "usage": vars(resp.usage).copy(),
                    "cost": round(resp.usage.cost(self.meter.pricing), 6),
                    "context_tokens": self.meter.context_tokens, "stop_reason": resp.stop_reason,
                    "thinking_dropped": dropped, "fallback": resp.fallback, "model": resp.model,
                    "calls": [], "edit": None}
            turns.append(turn)

            if resp.stop_reason == "refusal":
                status = "refusal"
                break
            if not tool_uses:
                final_text = "\n".join(b.get("text", "") for b in resp.content if b.get("type") == "text")
                if resp.stop_reason == "max_tokens":
                    status = "max_tokens"
                break

            if self.store:
                self.store.write(messages)

            results = []
            for tu in tool_uses:
                out = self.executor.execute(tu.get("name", ""), tu.get("input"))
                counters["tool_calls"] += 1
                counters["timeouts"] += int(bool(out.exec and out.exec.timed_out))
                counters["tool_errors"] += int(out.is_error)
                turn["calls"].append(out.record or {"tool": tu.get("name"), "error": out.is_error})
                block = {"type": "tool_result", "tool_use_id": tu["id"], "content": out.text}
                if out.is_error:
                    block["is_error"] = True
                results.append(block)

            note = None
            pre_edit = None
            if self.store:
                changed, data = self.store.read_if_changed()
                if changed:
                    err = _parse_and_validate(data, [tu["id"] for tu in tool_uses])
                    if isinstance(err, str):
                        counters["edits_rejected"] += 1
                        turn["edit"] = {"adopted": False, "reason": err}
                        note = f"[harness] transcript.json edit rejected ({err}); the previous context was kept."
                    else:
                        before = len(json.dumps(messages))
                        pre_edit = messages
                        messages = err
                        counters["edits_adopted"] += 1
                        turn["edit"] = {"adopted": True, "chars_before": before, "chars_after": len(json.dumps(messages)),
                                        "messages_before": len(pre_edit), "messages_after": len(messages)}

            user_content: list[dict] = list(results)
            tail = [t for t in (note, self.meter.footer() if cfg.status_footer else None) if t]
            if tail:
                user_content.append({"type": "text", "text": "\n".join(tail)})
            user_msg = {"role": "user", "content": user_content}
            messages.append(user_msg)
            if pre_edit is not None:  # what to fall back to if the API rejects the edited history
                last_good = pre_edit + [copy.deepcopy(user_msg)]

            if cfg.compaction_threshold_tokens and self.meter.context_tokens >= cfg.compaction_threshold_tokens:
                messages = self._compact(task, messages)
                last_good = None
                counters["compactions"] += 1
                turn["compacted"] = True

        tot_calls = [c for t in turns for c in t["calls"]]
        totals = {
            "turns": len(turns),
            "cost_usd": round(self.meter.cost, 6),
            "input_tokens_total": self.meter.total_in,
            "cached_tokens_total": self.meter.total_cached,
            "output_tokens_total": self.meter.total_out,
            "peak_context_tokens": max((t["context_tokens"] for t in turns), default=0),
            "wall_s": round(time.monotonic() - start, 2),
            "tool_exec_s": round(sum(c.get("duration_s", 0) for c in tot_calls), 2),
            "final_messages": len(messages),
            "thinking_blocks_in_final_context": count_blocks(messages, "thinking"),
            **counters,
        }
        return RunResult(status=status, final_text=final_text, turns=turns, totals=totals, error=error,
                         messages=messages)

    # ------------------------------------------------------------------------------
    def _compact(self, task: str, messages: list[dict]) -> list[dict]:
        """Threshold auto-compaction for the ablation: summarise, then restart from the summary alone."""
        req = copy.deepcopy(messages)
        last = req[-1]
        last["content"] = list(last["content"]) + [{"type": "text", "text": COMPACTION_REQUEST}]
        resp: ModelResponse = self.client.create(system=self.system, tools=self.tools, messages=req,
                                                 tool_choice={"type": "none"})
        self.meter.add_aux(resp.usage)
        summary = "\n".join(b.get("text", "") for b in resp.content if b.get("type") == "text")
        return [{"role": "user", "content": f"{task}\n\n<progress-summary>\n{summary}\n</progress-summary>\n"
                                            "The conversation above was compacted. Continue the task."}]


def _parse_and_validate(data: bytes | None, pending: list[str]):
    if data is None:
        return "transcript.json was deleted"
    try:
        edited = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return f"invalid JSON: {e}"
    err = validate(edited, pending)
    return err if err else edited


def _append_note(messages: list[dict], text: str) -> None:
    last = messages[-1]
    if last.get("role") == "user" and isinstance(last.get("content"), list):
        last["content"] = list(last["content"]) + [{"type": "text", "text": text}]
    else:
        messages.append({"role": "user", "content": text})


def _is_bad_request(e: Exception) -> bool:
    return type(e).__name__ == "BadRequestError" or getattr(e, "status_code", None) == 400

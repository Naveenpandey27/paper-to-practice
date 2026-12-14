"""Model clients. `AnthropicClient` calls the Claude Messages API; `ScriptedClient` replays a fixed
script so the whole loop can be tested offline.

Claude-specific detail the paper does not cover: on Claude Opus 5.5 every thinking block is bound
to the exact conversation prefix that produced it. Freehand lets the model rewrite that prefix, so
we opt into `prefix_mismatch_behavior: "drop_block"` (instead of a 400) and record every dropped
block reported in `input_transformations`. That number is the hidden price of self-editing on this
platform, and the experiments report it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Protocol

from .meter import TurnUsage

THINKING_BINDING_BETA = "thinking-binding-controls-2026-08-01"
FALLBACK_BETA = "server-side-fallback-2026-07-01"


@dataclass
class ModelResponse:
    content: list[dict]
    stop_reason: str
    usage: TurnUsage
    model: str = ""
    input_transformations: list[dict] = field(default_factory=list)
    fallback: bool = False
    request_id: str | None = None


class ModelClient(Protocol):
    model: str

    def create(self, *, system: str, tools: list[dict], messages: list[dict],
               tool_choice: dict | None = None) -> ModelResponse: ...


class AnthropicClient:
    def __init__(self, model: str = "claude-opus-5-5", effort: str = "high", max_tokens: int = 64000,
                 fallbacks: str | None = "default", client=None):
        import anthropic

        self.anthropic = anthropic
        self.client = client or anthropic.Anthropic()
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.fallbacks = fallbacks

    def create(self, *, system: str, tools: list[dict], messages: list[dict],
               tool_choice: dict | None = None) -> ModelResponse:
        betas = [THINKING_BINDING_BETA]
        kwargs: dict = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            tools=tools,
            messages=messages,
            thinking={"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}},
            output_config={"effort": self.effort},
            cache_control={"type": "ephemeral"},  # automatic caching of the growing prefix
        )
        if tool_choice:
            kwargs["tool_choice"] = tool_choice
        if self.fallbacks:
            betas.append(FALLBACK_BETA)
            kwargs["fallbacks"] = self.fallbacks
        kwargs["betas"] = betas
        with self.client.beta.messages.stream(**kwargs) as stream:
            msg = stream.get_final_message()

        u = msg.usage
        usage = TurnUsage(
            input_tokens=u.input_tokens or 0,
            cache_read=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write=getattr(u, "cache_creation_input_tokens", 0) or 0,
            output_tokens=u.output_tokens or 0,
        )
        transforms = [t.model_dump(mode="json") for t in (getattr(msg, "input_transformations", None) or [])]
        fallback = any(getattr(it, "type", "") == "fallback_message" for it in (getattr(u, "iterations", None) or []))
        return ModelResponse(
            content=[b.model_dump(mode="json", exclude_none=True) for b in msg.content],
            stop_reason=msg.stop_reason or "",
            usage=usage,
            model=msg.model,
            input_transformations=transforms,
            fallback=fallback,
            request_id=getattr(msg, "_request_id", None),
        )


# A step returns the assistant content blocks for that turn. It receives the current messages so a
# script can react (e.g. to tool output) - tests use this to emulate a model editing its transcript.
Step = Callable[[list[dict]], list[dict]]


class ScriptedClient:
    """Deterministic stand-in for a model: a list of steps, one per turn."""

    model = "scripted"

    def __init__(self, steps: list[Step | list[dict]], tokens_per_turn: int = 100):
        self.steps = list(steps)
        self.calls: list[dict] = []
        self.tokens_per_turn = tokens_per_turn

    def create(self, *, system: str, tools: list[dict], messages: list[dict],
               tool_choice: dict | None = None) -> ModelResponse:
        import copy
        import json

        self.calls.append({"system": system, "tools": tools, "messages": copy.deepcopy(messages),
                           "tool_choice": tool_choice})
        if tool_choice and tool_choice.get("type") == "none":  # compaction request
            content = [{"type": "text", "text": "SUMMARY: progress so far (scripted)."}]
        elif not self.steps:
            content = [{"type": "text", "text": "done"}]
        else:
            step = self.steps.pop(0)
            content = step(messages) if callable(step) else step
        size = len(json.dumps(messages)) // 4
        return ModelResponse(
            content=content,
            stop_reason="tool_use" if any(b.get("type") == "tool_use" for b in content) else "end_turn",
            usage=TurnUsage(input_tokens=size, output_tokens=self.tokens_per_turn),
            model=self.model,
        )


def bash_call(command: str, timeout_s: int | None = None, call_id: str | None = None, text: str | None = None) -> list[dict]:
    """Helper for scripts: an assistant turn that calls bash once."""
    import uuid

    inp: dict = {"command": command}
    if timeout_s is not None:
        inp["timeout_s"] = timeout_s
    blocks = [{"type": "text", "text": text}] if text else []
    blocks.append({"type": "tool_use", "id": call_id or f"toolu_{uuid.uuid4().hex[:12]}", "name": "bash", "input": inp})
    return blocks


def final(text: str = "Done.") -> list[dict]:
    return [{"type": "text", "text": text}]

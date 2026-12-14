"""Memory as a file: the conversation lives in the sandbox as transcript.json, in the provider's
native message format, and the model may rewrite it with ordinary shell commands.

Protocol (Appendix B, adapted so the pending tool call is always well-formed):
  1. After the model's turn t is appended, the harness serialises `messages` to transcript.json.
  2. The model's bash calls from turn t run; any of them may edit the file.
  3. If the file changed, the harness validates the edited array and adopts it; otherwise (or if it
     is malformed) it keeps its own copy and tells the model why the edit was rejected.
  4. Tool results + the status footer are appended and the next request is sent.
"""

from __future__ import annotations

import hashlib
import json

from .sandbox import Sandbox


def serialize(messages: list[dict]) -> bytes:
    return json.dumps(messages, ensure_ascii=False, indent=1).encode("utf-8")


def digest(data: bytes | None) -> str | None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


class TranscriptStore:
    def __init__(self, sandbox: Sandbox, path: str):
        self.sb = sandbox
        self.path = path
        self._last_written: str | None = None

    def write(self, messages: list[dict]) -> None:
        data = serialize(messages)
        self.sb.write_file(self.path, data)
        self._last_written = digest(data)

    def read_if_changed(self) -> tuple[bool, bytes | None]:
        data = self.sb.read_file(self.path)
        return digest(data) != self._last_written, data


def validate(edited, pending_tool_ids: list[str]) -> str | None:
    """Return an error message, or None if the edited transcript can be adopted."""
    if not isinstance(edited, list) or not edited:
        return "transcript must be a non-empty JSON array of messages"
    for i, m in enumerate(edited):
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant", "system"):
            return f"message {i} must be an object with role user/assistant/system"
        c = m.get("content")
        if not (isinstance(c, str) or isinstance(c, list)):
            return f"message {i} content must be a string or a list of blocks"
        if isinstance(c, list):
            for j, b in enumerate(c):
                if not isinstance(b, dict) or "type" not in b:
                    return f"message {i} block {j} must be an object with a type"
    if edited[0].get("role") != "user":
        return "the first message must have role user"
    last = edited[-1]
    if last.get("role") != "assistant" or not isinstance(last.get("content"), list):
        return "the last message must remain the assistant turn that is currently calling tools"
    ids = {b.get("id") for b in last["content"] if b.get("type") == "tool_use"}
    missing = [t for t in pending_tool_ids if t not in ids]
    if missing:
        return f"the last assistant message must keep its pending tool_use blocks {missing}"
    # every tool_use earlier in the history needs a matching tool_result right after it
    for i, m in enumerate(edited[:-1]):
        if m.get("role") != "assistant" or not isinstance(m.get("content"), list):
            continue
        uses = [b.get("id") for b in m["content"] if b.get("type") == "tool_use"]
        if not uses:
            continue
        nxt = edited[i + 1] if i + 1 < len(edited) else None
        got = set()
        if nxt and nxt.get("role") == "user" and isinstance(nxt.get("content"), list):
            got = {b.get("tool_use_id") for b in nxt["content"] if b.get("type") == "tool_result"}
        if set(uses) - got:
            return (f"message {i} has tool_use blocks without matching tool_result blocks in message {i + 1}; "
                    "remove the tool_use and its tool_result together, or summarise both into text")
    return None


def count_blocks(messages: list[dict], btype: str) -> int:
    n = 0
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            n += sum(1 for b in c if isinstance(b, dict) and b.get("type") == btype)
    return n

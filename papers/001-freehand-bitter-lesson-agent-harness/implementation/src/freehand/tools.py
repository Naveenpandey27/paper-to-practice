"""Tool schemas and executors.

Freehand exposes exactly one tool: bash(command, timeout_s?). The `prescriptive` variant
adds the specialised wrappers mainstream harnesses ship (Table 1, axis A2).
"""

from __future__ import annotations

import json
import shlex
from dataclasses import dataclass, field

from .config import HarnessConfig
from .sandbox import ExecResult, Sandbox


@dataclass
class ToolOutcome:
    text: str
    is_error: bool = False
    exec: ExecResult | None = None
    record: dict = field(default_factory=dict)  # logged per call for analysis


def _bash_schema(cfg: HarnessConfig) -> dict:
    props: dict = {"command": {"type": "string", "description": "Command run with `bash -lc` in the working directory."}}
    desc = "Run a bash command. Returns combined stdout/stderr and the exit code."
    if cfg.allow_timeout_param:
        props["timeout_s"] = {
            "type": "integer",
            "description": f"Seconds before the command is killed (1-{cfg.max_timeout_s}, default {cfg.default_timeout_s}).",
        }
    else:
        desc += f" Commands are killed after {cfg.fixed_timeout_s} seconds."
    return {
        "name": "bash",
        "description": desc,
        "input_schema": {"type": "object", "properties": props, "required": ["command"], "additionalProperties": False},
        "eager_input_streaming": True,
    }


_PRESCRIPTIVE_TOOLS = [
    {
        "name": "read_file",
        "description": "Read a text file. Returns numbered lines. Use offset/limit for large files.",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string"}, "offset": {"type": "integer"}, "limit": {"type": "integer"}},
            "required": ["path"], "additionalProperties": False},
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a file with the given content.",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"], "additionalProperties": False},
    },
    {
        "name": "edit_file",
        "description": "Replace exactly one occurrence of old_text with new_text in a file. The file must have been read first.",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}},
            "required": ["path", "old_text", "new_text"], "additionalProperties": False},
    },
    {
        "name": "list_dir",
        "description": "List a directory (non-recursive by default).",
        "input_schema": {"type": "object", "properties": {
            "path": {"type": "string"}, "recursive": {"type": "boolean"}},
            "required": ["path"], "additionalProperties": False},
    },
    {
        "name": "search",
        "description": "Search file contents with a regular expression. Returns matching lines with file:line prefixes.",
        "input_schema": {"type": "object", "properties": {
            "pattern": {"type": "string"}, "path": {"type": "string"}},
            "required": ["pattern"], "additionalProperties": False},
    },
]


def tool_schemas(cfg: HarnessConfig) -> list[dict]:
    tools = [_bash_schema(cfg)]
    if cfg.toolset == "prescriptive":
        tools = [dict(t, eager_input_streaming=True) for t in _PRESCRIPTIVE_TOOLS] + tools
    return tools


class ToolExecutor:
    def __init__(self, cfg: HarnessConfig, sandbox: Sandbox):
        self.cfg = cfg
        self.sb = sandbox
        self._read_paths: set[str] = set()

    # -- helpers ---------------------------------------------------------------------
    def _cap(self, text: str) -> str:
        n = self.cfg.max_output_chars
        if len(text) <= n:
            return text
        head, tail = text[: n // 2], text[-n // 2:]
        return f"{head}\n[... {len(text) - n} characters omitted by the harness output cap ...]\n{tail}"

    def _sh(self, command: str, timeout_s: int = 60) -> ExecResult:
        return self.sb.run(command, timeout_s)

    # -- dispatch --------------------------------------------------------------------
    def execute(self, name: str, tool_input) -> ToolOutcome:
        if not isinstance(tool_input, dict):
            return ToolOutcome("Error: tool input must be a JSON object.", is_error=True)
        try:
            if name == "bash":
                return self._bash(tool_input)
            if self.cfg.toolset == "prescriptive":
                fn = {"read_file": self._read_file, "write_file": self._write_file, "edit_file": self._edit_file,
                      "list_dir": self._list_dir, "search": self._search}.get(name)
                if fn:
                    return fn(tool_input)
            return ToolOutcome(f"Error: unknown tool {name!r}.", is_error=True)
        except (KeyError, TypeError, ValueError) as e:
            return ToolOutcome(f"Error: invalid input for {name}: {e}", is_error=True)

    def _bash(self, inp: dict) -> ToolOutcome:
        command = inp.get("command")
        if not isinstance(command, str) or not command.strip():
            return ToolOutcome("Error: `command` must be a non-empty string.", is_error=True)
        if self.cfg.allow_timeout_param:
            t = inp.get("timeout_s", self.cfg.default_timeout_s)
            if isinstance(t, bool) or not isinstance(t, (int, float)) or not 1 <= t <= self.cfg.max_timeout_s:
                return ToolOutcome(f"Error: timeout_s must be an integer in [1, {self.cfg.max_timeout_s}].", is_error=True)
            timeout = int(t)
        else:
            if "timeout_s" in inp:
                return ToolOutcome("Error: unexpected parameter timeout_s.", is_error=True)
            timeout = int(self.cfg.fixed_timeout_s or self.cfg.default_timeout_s)
        res = self.sb.run(command, timeout)
        text = self._cap(res.output)
        if res.timed_out:
            text += f"\n[command killed after {timeout}s timeout]"
        text += f"\n[exit code {res.exit_code}]"
        rec = {"tool": "bash", "command": command[:2000], "timeout_s": timeout,
               "requested_timeout": inp.get("timeout_s"), "duration_s": round(res.duration_s, 3),
               "timed_out": res.timed_out, "exit_code": res.exit_code, "output_chars": len(res.output)}
        return ToolOutcome(text, is_error=False, exec=res, record=rec)

    def _abs(self, path: str) -> str:
        return path if path.startswith("/") else f"{self.cfg.workdir.rstrip('/')}/{path}"

    def _read_file(self, inp: dict) -> ToolOutcome:
        path = self._abs(inp["path"])
        offset = int(inp.get("offset") or 1)
        limit = int(inp.get("limit") or 2000)
        q = shlex.quote(path)
        res = self._sh(f"test -f {q} || {{ echo 'No such file: {path}'; exit 1; }}; "
                       f"awk -v s={offset} -v n={limit} 'NR>=s && NR<s+n {{printf \"%6d\\t%s\\n\", NR, $0}}' {q}")
        if res.exit_code == 0:
            self._read_paths.add(path)
        return ToolOutcome(self._cap(res.output), is_error=res.exit_code != 0,
                           record={"tool": "read_file", "path": path, "output_chars": len(res.output)})

    def _write_file(self, inp: dict) -> ToolOutcome:
        path = self._abs(inp["path"])
        self.sb.write_file(path, str(inp["content"]).encode("utf-8"))
        self._read_paths.add(path)
        return ToolOutcome(f"Wrote {len(inp['content'])} characters to {path}.", record={"tool": "write_file", "path": path})

    def _edit_file(self, inp: dict) -> ToolOutcome:
        path = self._abs(inp["path"])
        if path not in self._read_paths:
            return ToolOutcome(f"Error: you must read_file {path} before editing it.", is_error=True,
                               record={"tool": "edit_file", "path": path, "rejected": "read-before-edit"})
        raw = self.sb.read_file(path)
        if raw is None:
            return ToolOutcome(f"Error: no such file {path}.", is_error=True)
        text = raw.decode("utf-8", errors="replace")
        n = text.count(inp["old_text"])
        if n != 1:
            return ToolOutcome(f"Error: old_text must match exactly once (found {n}).", is_error=True,
                               record={"tool": "edit_file", "path": path, "matches": n})
        self.sb.write_file(path, text.replace(inp["old_text"], inp["new_text"], 1).encode("utf-8"))
        return ToolOutcome(f"Edited {path}.", record={"tool": "edit_file", "path": path})

    def _list_dir(self, inp: dict) -> ToolOutcome:
        path = shlex.quote(self._abs(inp["path"]))
        cmd = f"find {path} -maxdepth 4 | sort | head -2000" if inp.get("recursive") else f"ls -la {path}"
        res = self._sh(cmd)
        return ToolOutcome(self._cap(res.output), is_error=res.exit_code != 0, record={"tool": "list_dir"})

    def _search(self, inp: dict) -> ToolOutcome:
        path = shlex.quote(self._abs(inp.get("path") or "."))
        res = self._sh(f"grep -rnE -- {shlex.quote(inp['pattern'])} {path} | head -500")
        out = res.output or "No matches."
        return ToolOutcome(self._cap(out), record={"tool": "search", "pattern": inp["pattern"][:200]})


def dumps_input(x) -> str:
    return json.dumps(x, ensure_ascii=False)

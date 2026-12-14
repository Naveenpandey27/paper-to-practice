"""Freehand: a from-the-paper reimplementation of the minimal agent harness in
Zeng et al., "Freehand: The Bitter Lesson Comes to Agent Harnesses" (arXiv:2612.02442).

"Give the model a shell, its own memory, and a meter - and let it decide everything else."
"""

from .agent import Agent, RunResult, system_prompt
from .config import VARIANTS, HarnessConfig, load_config
from .model import AnthropicClient, ScriptedClient, bash_call, final
from .sandbox import DockerSandbox, LocalSandbox

__all__ = ["Agent", "RunResult", "system_prompt", "HarnessConfig", "VARIANTS", "load_config",
           "AnthropicClient", "ScriptedClient", "bash_call", "final", "DockerSandbox", "LocalSandbox"]
__version__ = "0.1.0"

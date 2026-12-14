"""Harness configuration and the four variants used in the experiments.

Each variant changes exactly the axes the paper ablates (Section 5.2 / Appendix E):

  freehand            A1 descriptive prompt | A2 bash + model-set timeout | A3 self-managed transcript + meter
  fixed-timeout       same, but bash has no timeout_s and a hard 30 s cutoff  (isolates A2 timing control)
  prescriptive        rule-heavy prompt + 6 specialised tools, bash cut off at 120 s; keeps A3
                      (mirrors the paper's "Freehand (+Codex Prompt+Tools)" arm)
  no-self-management  no transcript file, no meter, threshold auto-compaction instead (mirrors
                      "Freehand (w/o Self-Management)")
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class HarnessConfig:
    variant: str = "freehand"
    model: str = "claude-opus-5-5"
    effort: str = "high"  # the paper runs every model at high reasoning effort
    max_tokens: int = 64000  # per response; requests are streamed so this does not time out

    # --- A1: strategy -------------------------------------------------------------
    prompt: str = "freehand"  # freehand | no-self-management | prescriptive

    # --- A2: execution --------------------------------------------------------------
    toolset: str = "bash"  # bash | prescriptive
    allow_timeout_param: bool = True  # expose bash(timeout_s?) to the model
    default_timeout_s: int = 120  # Appendix B default when timeout_s is omitted
    fixed_timeout_s: int | None = None  # hard cutoff when the model may not choose
    max_timeout_s: int = 86_400

    # --- A3: memory -----------------------------------------------------------------
    self_management: bool = True  # editable transcript.json
    status_footer: bool = True  # one-line meter after every turn
    compaction_threshold_tokens: int | None = None  # threshold auto-compaction (ablation only)

    # --- Boundaries (host-side, not decisions about *how* to solve the task) ----------
    max_turns: int = 250
    max_cost_usd: float = 6.0
    max_wall_s: int = 3 * 3600
    max_output_chars: int = 400_000  # safety cap on a single tool output (paper sets none)

    # --- API behaviour ----------------------------------------------------------------
    # Server-side refusal fallback. A fallback switches models mid-run, so every run records
    # whether one happened (run.fallback_turns) and analysis can exclude those runs.
    fallbacks: str | None = "default"
    session_dir: str = "/freehand"  # $FREEHAND_SESSION in the paper
    workdir: str = "/workspace"

    @property
    def transcript_path(self) -> str:
        return f"{self.session_dir.rstrip('/')}/transcript.json"

    def to_dict(self) -> dict:
        return asdict(self)

    def with_(self, **kw) -> "HarnessConfig":
        return replace(self, **kw)


VARIANTS: dict[str, HarnessConfig] = {
    "freehand": HarnessConfig(variant="freehand"),
    "fixed-timeout": HarnessConfig(
        variant="fixed-timeout", allow_timeout_param=False, fixed_timeout_s=30
    ),
    "prescriptive": HarnessConfig(
        variant="prescriptive",
        prompt="prescriptive",
        toolset="prescriptive",
        allow_timeout_param=False,
        fixed_timeout_s=120,
        status_footer=False,
    ),
    "no-self-management": HarnessConfig(
        variant="no-self-management",
        prompt="no-self-management",
        self_management=False,
        status_footer=False,
        # The paper compacts at 90% of the model's window. With a 1M window that never fires on
        # small tasks, so we apply 90% of a nominal 128K window. Documented in experiment-02.
        compaction_threshold_tokens=int(0.9 * 128_000),
    ),
}


def load_config(variant: str, overrides: dict | None = None) -> HarnessConfig:
    if variant not in VARIANTS:
        raise KeyError(f"unknown variant {variant!r}; choose from {sorted(VARIANTS)}")
    cfg = VARIANTS[variant]
    if overrides:
        cfg = cfg.with_(**overrides)
    return cfg


def load_config_file(path: str | Path) -> HarnessConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    variant = data.pop("variant", "freehand")
    return load_config(variant, data)


@dataclass
class Pricing:
    """USD per million tokens (list prices; Appendix C uses the same Opus 5.5 rates)."""

    input: float
    cache_read: float
    cache_write: float
    output: float


PRICING: dict[str, Pricing] = {
    "claude-opus-5-5": Pricing(input=4.00, cache_read=0.20, cache_write=5.00, output=20.00),
    "claude-sonnet-5-5": Pricing(input=2.00, cache_read=0.10, cache_write=2.50, output=10.00),
    "scripted": Pricing(0.0, 0.0, 0.0, 0.0),
}


def pricing_for(model: str) -> Pricing:
    return PRICING.get(model, PRICING["claude-opus-5-5"])


__all__ = ["HarnessConfig", "VARIANTS", "load_config", "load_config_file", "PRICING", "pricing_for", "Pricing"]

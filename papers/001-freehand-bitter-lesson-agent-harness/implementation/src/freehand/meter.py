"""The meter: per-turn usage accounting, cost at list prices, and the one-line status footer.

Footer format follows Appendix B:
  [harness] turn <t> | context <c> tokens | total in <i> (cached <k>) out <o> | $<d> | <m> min elapsed
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .config import Pricing


@dataclass
class TurnUsage:
    input_tokens: int = 0  # uncached input
    cache_read: int = 0
    cache_write: int = 0
    output_tokens: int = 0

    @property
    def total_input(self) -> int:
        return self.input_tokens + self.cache_read + self.cache_write

    def cost(self, p: Pricing) -> float:
        return (self.input_tokens * p.input + self.cache_read * p.cache_read
                + self.cache_write * p.cache_write + self.output_tokens * p.output) / 1e6


@dataclass
class Meter:
    pricing: Pricing
    start: float = field(default_factory=time.monotonic)
    turns: list[TurnUsage] = field(default_factory=list)
    aux: list[TurnUsage] = field(default_factory=list)  # e.g. compaction calls

    def add_turn(self, u: TurnUsage) -> None:
        self.turns.append(u)

    def add_aux(self, u: TurnUsage) -> None:
        self.aux.append(u)

    def _all(self):
        return self.turns + self.aux

    @property
    def total_in(self) -> int:
        return sum(u.total_input for u in self._all())

    @property
    def total_cached(self) -> int:
        return sum(u.cache_read for u in self._all())

    @property
    def total_out(self) -> int:
        return sum(u.output_tokens for u in self._all())

    @property
    def cost(self) -> float:
        return sum(u.cost(self.pricing) for u in self._all())

    @property
    def context_tokens(self) -> int:
        """Size of the active context after the last turn: what was sent plus what came back."""
        if not self.turns:
            return 0
        last = self.turns[-1]
        return last.total_input + last.output_tokens

    @property
    def elapsed_min(self) -> float:
        return (time.monotonic() - self.start) / 60

    def footer(self) -> str:
        return (f"[harness] turn {len(self.turns)} | context {self.context_tokens} tokens | "
                f"total in {self.total_in} (cached {self.total_cached}) out {self.total_out} | "
                f"${self.cost:.2f} | {self.elapsed_min:.1f} min elapsed")

"""Configuration objects shared by the engine, transforms and CLI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class HumanizeConfig:
    """Knobs that control how aggressively a text is rewritten.

    Attributes:
        intensity: Global rewrite strength in [0, 1]. Scales every transform.
        colloquial: Contract formal words and add conversational connectors.
        opinions: Inject first-person stance markers. Off for technical docs.
        rhythm: Reshape sentence-length distribution (the burstiness signal).
        punctuation: Allow dashes / ellipses in place of some full stops.
        target_burstiness: Desired coefficient-of-variation target in [0, 1].
        seed: Random seed. Same seed + same input always gives same output.
        candidates: Independent rewrites to generate; the lowest-risk one wins.
            More candidates cost more time but make a bad roll much less likely.
        protected_patterns: Extra regexes whose matches are never rewritten.
    """

    intensity: float = 0.72
    colloquial: bool = True
    opinions: bool = True
    rhythm: bool = True
    punctuation: bool = True
    target_burstiness: float = 0.72
    seed: int | None = None
    candidates: int = 5
    protected_patterns: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.intensity = _clamp(self.intensity, 0.0, 1.0)
        self.target_burstiness = _clamp(self.target_burstiness, 0.0, 1.0)
        self.candidates = max(1, int(self.candidates))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HumanizeConfig":
        """Build a config from a partial mapping, ignoring unknown keys."""
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, float(value)))

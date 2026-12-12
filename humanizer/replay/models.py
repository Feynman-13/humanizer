"""Data structures for the writing-replay forger.

A replay compiles in two stages: ``planner`` turns a finished document into a
sequence of ``Thought`` units (the simulated human writing process), then
``script`` turns those thoughts into a concrete, timed ``ReplayScript``.
The script is fully materialised before execution so it can be inspected,
serialised, diffed and replayed deterministically from a seed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Boundary = Literal["paragraph", "sentence", "clause", "continuation"]


@dataclass(frozen=True)
class Thought:
    """One cognitive unit a writer works through before putting words down.

    ``span`` is a verbatim slice of the source; concatenating every thought's
    span in order reproduces the document byte for byte. The other fields
    describe the human process that produced the span.
    """

    span: str
    intent: str
    boundary: Boundary
    hesitation: float
    revise: bool = False


@dataclass(frozen=True)
class ThinkingPlan:
    """The simulated thinking process behind a document."""

    thoughts: tuple[Thought, ...]
    source: str = "heuristic"  # "heuristic" | "llm"
    model: str | None = None


@dataclass(frozen=True)
class Stroke:
    """A single keystroke and the wait before it, in milliseconds."""

    key: str  # printable char, or "\b" / "\n" / "\t"
    delay_ms: int


@dataclass(frozen=True)
class Action:
    """One beat of the replay: a pause, a burst of typing, or an OBS control."""

    kind: Literal["type", "pause", "control", "activity"]
    label: str
    strokes: tuple[Stroke, ...] = ()
    pause_ms: int = 0
    control: str | None = None  # "record.start" | "record.stop"
    activity: str | None = None  # "mouse_drift" | "glance"
    activity_data: tuple[int, int] = ()  # relative (dx, dy) for a mouse drift


@dataclass(frozen=True)
class ReplayScript:
    """A fully timed, deterministic script ready to execute or inspect."""

    actions: tuple[Action, ...]
    plan: ThinkingPlan
    seed: int | None
    speed: float

    @property
    def total_ms(self) -> int:
        return sum(
            a.pause_ms + sum(s.delay_ms for s in a.strokes) for a in self.actions
        )

    @property
    def keystrokes(self) -> int:
        return sum(len(a.strokes) for a in self.actions if a.kind == "type")

    @property
    def pauses(self) -> int:
        return sum(1 for a in self.actions if a.kind == "pause")

    @property
    def activities(self) -> int:
        return sum(1 for a in self.actions if a.kind == "activity")

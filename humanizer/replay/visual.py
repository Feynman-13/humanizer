"""Pure geometry helpers behind the visual replay editor.

The Tk widget only paints rectangles; all decisions about where a beat lands on
the timeline live here so the layout can be tested without a display server.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import ReplayScript, ThinkingPlan

COLORS = {
    "pause": "#f0a35e",      # hesitation before a thought
    "type": "#4ea8de",       # keystroke burst
    "control": "#8fd694",    # OBS start / stop
    "activity": "#b58ce8",   # glance / cursor drift
}


@dataclass(frozen=True)
class Segment:
    """One action drawn on the timeline."""

    index: int
    kind: str
    label: str
    start_ms: int
    end_ms: int
    x: float
    width: float
    color: str

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms


@dataclass(frozen=True)
class Tick:
    x: float
    label: str


def action_duration_ms(action) -> int:
    """Wall-clock cost of one action, in milliseconds."""
    return action.pause_ms + sum(stroke.delay_ms for stroke in action.strokes)


def layout(script: ReplayScript, width: float) -> list[Segment]:
    """Scale every action into a horizontal strip of exactly *width* pixels.

    Zero-length OBS controls get one weight unit, so they stay clickable
    instead of collapsing to a hairline next to a 6-second paragraph pause.
    """
    if width <= 0:
        return []
    durations = [action_duration_ms(a) for a in script.actions]
    weights = [max(d, 1) for d in durations]
    total_weight = sum(weights)
    if not total_weight:
        return []

    segments: list[Segment] = []
    x = 0.0
    elapsed = 0
    for index, (action, duration, weight) in enumerate(
        zip(script.actions, durations, weights)
    ):
        seg_width = weight / total_weight * width
        segments.append(
            Segment(
                index=index,
                kind=action.kind,
                label=action.label,
                start_ms=elapsed,
                end_ms=elapsed + duration,
                x=x,
                width=seg_width,
                color=COLORS[action.kind],
            )
        )
        x += seg_width
        elapsed += duration
    return segments


def ticks(width: float, total_ms: int, count: int = 6) -> list[Tick]:
    """Evenly spaced time ruler for the timeline."""
    if width <= 0 or count < 2:
        return []
    step = (count - 1)
    return [
        Tick(i / step * width, format_duration(total_ms * i / step))
        for i in range(count)
    ]


def format_duration(ms: float) -> str:
    """Compact clock label: 820ms, 12.4s, or 1:07."""
    seconds = ms / 1000.0
    if seconds < 1:
        return f"{int(ms)}ms"
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02d}"


def thought_rows(plan: ThinkingPlan) -> list[tuple[int, str, str, str, str, str]]:
    """Rows for the thought tree: index, boundary, hesitation, revise, intent, span."""
    return [
        (
            index + 1,
            thought.boundary,
            f"{thought.hesitation:.2f}",
            "yes" if thought.revise else "-",
            thought.intent,
            thought.span.replace("\n", "\\n")[:80],
        )
        for index, thought in enumerate(plan.thoughts)
    ]

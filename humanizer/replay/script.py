"""Compile a thinking plan into a fully timed replay script."""

from __future__ import annotations

import json
import random
from dataclasses import asdict, replace
from pathlib import Path

from . import timing
from .models import Action, ReplayScript, Stroke, ThinkingPlan, Thought


def _typed(
    text: str,
    rng: random.Random,
    speed: float,
    *,
    backspace: bool = False,
    first_extra: int = 0,
) -> list[Stroke]:
    delays = (
        timing.backspace_delays(len(text), rng, speed)
        if backspace
        else timing.stroke_delays(text, rng, speed)
    )
    strokes = [Stroke(ch, d) for ch, d in zip(text, delays)]
    if strokes and first_extra:
        head = strokes[0]
        strokes[0] = Stroke(head.key, head.delay_ms + first_extra)
    return strokes


def _strokes_for(thought: Thought, rng: random.Random, speed: float) -> list[Stroke]:
    """Build the keystrokes for one thought, including a possible correction."""
    span = thought.span
    strokes: list[Stroke] = []
    fix = timing.revision_point(span, rng) if thought.revise else None
    if fix is None:
        return _typed(span, rng, speed)

    start, end, typo = fix
    before, correct, after = span[:start], span[start:end], span[end:]
    strokes += _typed(before + typo, rng, speed)
    # Notice the slip, erase it, retype. The bump on the first backspace is the
    # reaction time; the bump on the first corrected key is the re-orientation.
    strokes += _typed("\b" * len(typo), rng, speed, backspace=True, first_extra=420)
    strokes += _typed(correct + after, rng, speed, first_extra=260)
    return strokes


def compile_script(
    text: str,
    plan: ThinkingPlan,
    *,
    seed: int | None = None,
    speed: float = 1.0,
    with_obs: bool = False,
) -> ReplayScript:
    """Materialise every pause and keystroke from the plan and source text."""
    rng = random.Random(seed)
    actions: list[Action] = []
    if with_obs:
        actions.append(Action("control", "start OBS recording", control="record.start"))

    for index, thought in enumerate(plan.thoughts, 1):
        pause = timing.pause_delay(thought.boundary, thought.hesitation, rng, speed)
        actions.append(
            Action(
                "pause",
                f"{thought.boundary} — {thought.intent}",
                pause_ms=pause,
            )
        )
        actions.append(
            Action("type", thought.intent, strokes=tuple(_strokes_for(thought, rng, speed)))
        )
        # Non-typing beats keep the recording from looking like one unbroken
        # paste: a short glance every 13th thought, a cursor nudge every 6th.
        if index % 13 == 0:
            actions.append(
                Action(
                    "activity",
                    "glance away from the screen",
                    pause_ms=timing.activity_pause("glance", rng, speed),
                    activity="glance",
                )
            )
        elif index % 6 == 0:
            dx, dy = timing.mouse_drift(rng)
            actions.append(
                Action(
                    "activity",
                    f"mouse drift ({dx:+d}, {dy:+d})",
                    pause_ms=timing.activity_pause("drift", rng, speed),
                    activity="mouse_drift",
                    activity_data=(dx, dy),
                )
            )

    if with_obs:
        actions.append(Action("control", "stop OBS recording", control="record.stop"))
    return ReplayScript(tuple(actions), plan, seed, speed)


def to_dict(script: ReplayScript) -> dict:
    """JSON-ready form of a script (top-level facts + action timeline)."""
    return {
        "seed": script.seed,
        "speed": script.speed,
        "source": script.plan.source,
        "model": script.plan.model,
        "thoughts": [asdict(t) for t in script.plan.thoughts],
        "total_ms": script.total_ms,
        "keystrokes": script.keystrokes,
        "actions": [asdict(a) for a in script.actions],
    }


def save_script(script: ReplayScript, path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(to_dict(script), ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_script(path: str | Path) -> ReplayScript:
    """Rebuild a script from a previously exported JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    thoughts = tuple(
        Thought(
            span=t["span"],
            intent=t["intent"],
            boundary=t["boundary"],
            hesitation=t["hesitation"],
            revise=t.get("revise", False),
        )
        for t in data["thoughts"]
    )
    plan = ThinkingPlan(
        thoughts, source=data.get("source", "script"), model=data.get("model")
    )
    actions: list[Action] = []
    for a in data["actions"]:
        strokes = tuple(Stroke(s["key"], int(s["delay_ms"])) for s in a.get("strokes", []))
        actions.append(
            Action(
                kind=a["kind"],
                label=a.get("label", ""),
                strokes=strokes,
                pause_ms=int(a.get("pause_ms", 0)),
                control=a.get("control"),
                activity=a.get("activity"),
                activity_data=tuple(a.get("activity_data", ())),
            )
        )
    return ReplayScript(
        tuple(actions), plan, data.get("seed"), float(data.get("speed", 1.0))
    )


def respeed_script(script: ReplayScript, speed: float) -> ReplayScript:
    """Retarget a compiled script to another speed without re-planning.

    Delays were divided by the original speed when the script was compiled, so
    scaling by ``old / new`` preserves the whole timeline shape. Backspace and
    reaction bumps scale with everything else.
    """
    factor = script.speed / max(0.1, float(speed))
    scale = lambda value: int(max(1, round(value * factor))) if value else 0
    actions = [
        replace(
            action,
            strokes=tuple(
                Stroke(stroke.key, scale(stroke.delay_ms))
                for stroke in action.strokes
            ),
            pause_ms=scale(action.pause_ms),
        )
        for action in script.actions
    ]
    return replace(script, actions=tuple(actions), speed=float(speed))


def with_record_controls(script: ReplayScript) -> ReplayScript:
    """Ensure a loaded script has OBS start/stop beats at its two ends."""
    starts = any(a.kind == "control" and a.control == "record.start" for a in script.actions)
    stops = any(a.kind == "control" and a.control == "record.stop" for a in script.actions)
    if starts and stops:
        return script
    actions = list(script.actions)
    if not stops:
        actions.append(Action("control", "stop OBS recording", control="record.stop"))
    if not starts:
        actions.insert(0, Action("control", "start OBS recording", control="record.start"))
    return replace(script, actions=tuple(actions))


def simulate_typing(script: ReplayScript) -> str:
    """Apply the script's keystrokes to a buffer — the tests use this to prove
    that every correction still lands on the exact original text."""
    out: list[str] = []
    for action in script.actions:
        for stroke in action.strokes:
            if stroke.key == "\b":
                if out:
                    out.pop()
            elif stroke.key in ("\n", "\t"):
                out.append(stroke.key)
            else:
                out.append(stroke.key)
    return "".join(out)

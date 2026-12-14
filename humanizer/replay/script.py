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


def _invalid(message: str) -> ValueError:
    return ValueError(f"invalid script JSON: {message}")


def _number(value: object, path: str) -> float | int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _invalid(f"{path} must be a number")
    return value


def load_script(path: str | Path) -> ReplayScript:
    """Rebuild a script from a previously exported JSON file.

    Bad shape raises ValueError naming the field, so the CLI reports it as a
    clean error instead of leaking KeyError/TypeError tracebacks.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise _invalid("top level must be an object")

    raw_thoughts = data.get("thoughts")
    raw_actions = data.get("actions")
    if not isinstance(raw_thoughts, list):
        raise _invalid("'thoughts' must be a list")
    if not isinstance(raw_actions, list):
        raise _invalid("'actions' must be a list")

    thoughts: list[Thought] = []
    for i, item in enumerate(raw_thoughts):
        where = f"thoughts[{i}]"
        if not isinstance(item, dict):
            raise _invalid(f"{where} must be an object")
        for field in ("span", "intent", "boundary", "hesitation"):
            if field not in item:
                raise _invalid(f"{where} missing '{field}'")
        for field in ("span", "intent"):
            if not isinstance(item[field], str):
                raise _invalid(f"{where}.{field} must be a string")
        if item["boundary"] not in ("paragraph", "sentence", "clause", "continuation"):
            raise _invalid(f"{where}.boundary is invalid")
        hesitation = _number(item["hesitation"], f"{where}.hesitation")
        revise = item.get("revise", False)
        if not isinstance(revise, bool):
            raise _invalid(f"{where}.revise must be a boolean")
        thoughts.append(
            Thought(
                span=item["span"],
                intent=item["intent"],
                boundary=item["boundary"],
                hesitation=float(hesitation),
                revise=revise,
            )
        )

    source = data.get("source", "script")
    model = data.get("model")
    if not isinstance(source, str) or (model is not None and not isinstance(model, str)):
        raise _invalid("'source' and 'model' must be strings")
    seed = data.get("seed")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise _invalid("'seed' must be an integer or null")
    speed = _number(data.get("speed", 1.0), "'speed'")
    if speed <= 0:
        raise _invalid("'speed' must be greater than zero")

    actions: list[Action] = []
    for i, item in enumerate(raw_actions):
        where = f"actions[{i}]"
        if not isinstance(item, dict):
            raise _invalid(f"{where} must be an object")
        kind = item.get("kind")
        if kind not in ("type", "pause", "control", "activity"):
            raise _invalid(f"{where}.kind is invalid")
        label = item.get("label", "")
        if not isinstance(label, str):
            raise _invalid(f"{where}.label must be a string")
        raw_strokes = item.get("strokes", [])
        if not isinstance(raw_strokes, list):
            raise _invalid(f"{where}.strokes must be a list")
        strokes: list[Stroke] = []
        for j, stroke in enumerate(raw_strokes):
            sw = f"{where}.strokes[{j}]"
            if not isinstance(stroke, dict):
                raise _invalid(f"{sw} must be an object")
            if "key" not in stroke or "delay_ms" not in stroke:
                raise _invalid(f"{sw} needs 'key' and 'delay_ms'")
            if not isinstance(stroke["key"], str):
                raise _invalid(f"{sw}.key must be a string")
            delay = _number(stroke["delay_ms"], f"{sw}.delay_ms")
            strokes.append(Stroke(stroke["key"], int(delay)))
        pause_ms = _number(item.get("pause_ms", 0), f"{where}.pause_ms")
        control = item.get("control")
        activity = item.get("activity")
        if control is not None and not isinstance(control, str):
            raise _invalid(f"{where}.control must be a string or null")
        if activity is not None and not isinstance(activity, str):
            raise _invalid(f"{where}.activity must be a string or null")
        raw_data = item.get("activity_data", ())
        if not isinstance(raw_data, (list, tuple)):
            raise _invalid(f"{where}.activity_data must be a list")
        activity_data = [
            int(_number(value, f"{where}.activity_data[]")) for value in raw_data
        ]
        actions.append(
            Action(
                kind=kind,
                label=label,
                strokes=tuple(strokes),
                pause_ms=int(pause_ms),
                control=control,
                activity=activity,
                activity_data=tuple(activity_data),
            )
        )

    plan = ThinkingPlan(tuple(thoughts), source=source, model=model)
    return ReplayScript(tuple(actions), plan, seed, float(speed))


def respeed_script(script: ReplayScript, speed: float) -> ReplayScript:
    """Recompile from the saved plan at *speed* — deterministic, no drift.

    Re-scaling floored delays loses information: a delay already clamped at its
    floor cannot be recovered by multiplying. Re-running the same seeded
    compiler on the source text gives the exact timeline ``compile_script``
    would have produced at the new speed.
    """
    new_speed = float(speed)
    text = "".join(t.span for t in script.plan.thoughts)
    with_obs = any(
        a.kind == "control" and a.control == "record.start"
        for a in script.actions
    )
    return compile_script(
        text, script.plan, seed=script.seed, speed=new_speed, with_obs=with_obs
    )


def with_record_controls(script: ReplayScript) -> ReplayScript:
    """Normalise controls: exactly one start at index 0, one stop at the end."""
    actions = [a for a in script.actions if a.kind != "control"]
    actions.insert(0, Action("control", "start OBS recording", control="record.start"))
    actions.append(Action("control", "stop OBS recording", control="record.stop"))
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

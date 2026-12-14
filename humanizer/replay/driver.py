"""Execute a compiled ReplayScript against the focused application.

Real keystrokes go to whatever window has focus, so Word's own timeline and
any screen recorder both see an ordinary person typing. The optional
``focus_title`` locates a window by a substring of its title and raises it
before the countdown. ``dry_run`` renders the timeline without touching the
keyboard, which is how the script is reviewed before a run.
"""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable

from .models import Action, ReplayScript

try:  # optional: only needed to actually send keystrokes
    import pyautogui  # type: ignore
except ImportError:  # pragma: no cover - depends on host install
    pyautogui = None  # type: ignore


def focus_window(title_part: str) -> bool:
    """Raise a window whose title contains *title_part*.

    Windows uses Win32 and macOS uses System Events; both live in
    :mod:`humanizer.platform` so this driver stays platform-neutral.
    """
    from ..platform import focus_window as platform_focus

    return platform_focus(title_part)


def _send(stroke_key: str) -> None:
    if pyautogui is None:
        raise RuntimeError("pyautogui is not installed; pip install pyautogui to type")
    if stroke_key == "\b":
        pyautogui.press("backspace")
    elif stroke_key == "\n":
        pyautogui.press("enter")
    elif stroke_key == "\t":
        pyautogui.press("tab")
    elif len(stroke_key) == 1 and ord(stroke_key) < 128:
        pyautogui.write(stroke_key)
    else:
        # write() cannot type CJK or other non-keyboard characters; paste them.
        try:
            import pyperclip  # type: ignore
        except ImportError as exc:  # pragma: no cover - depends on host install
            raise RuntimeError(
                "non-ASCII text needs pyperclip; pip install pyperclip"
            ) from exc
        pyperclip.copy(stroke_key)
        from ..platform import paste_keys

        pyautogui.hotkey(*paste_keys())


class ObsHook:
    """Minimal interface the driver expects from an OBS controller."""

    def start(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError


def _wait(seconds: float, stop_event: threading.Event | None) -> bool:
    """Sleep in small slices so a stop request lands between keys, not after."""
    if seconds <= 0:
        return stop_event is not None and stop_event.is_set()
    if stop_event is None:
        time.sleep(seconds)
        return False
    return stop_event.wait(seconds)


def execute(
    script: ReplayScript,
    *,
    focus_title: str | None = None,
    countdown: float = 3.0,
    dry_run: bool = False,
    obs: ObsHook | None = None,
    on_action: Callable[[int, Action], None] | None = None,
    stop_event: threading.Event | None = None,
) -> None:
    """Walk the script in order, sleeping and sending each keystroke."""
    def stopped() -> bool:
        return stop_event is not None and stop_event.is_set()

    if not dry_run and focus_title:
        if not focus_window(focus_title):
            raise RuntimeError(
                f"could not focus a window matching '{focus_title}'; "
                "open it or pass a different --focus-title"
            )

    if not dry_run and countdown > 0:
        for remaining in range(int(countdown), 0, -1):
            if stopped():
                return
            print(f"starting in {remaining}...", file=sys.stderr)
            if _wait(1.0, stop_event):
                return

    recording = False
    try:
        for index, action in enumerate(script.actions):
            if stopped():
                return
            if on_action:
                on_action(index, action)
            if action.kind == "control":
                if not dry_run and obs is not None:
                    if action.control == "record.start":
                        obs.start()
                        recording = True
                    elif action.control == "record.stop":
                        if recording:
                            recording = False
                            obs.stop()
                continue
            if action.kind == "pause":
                if not dry_run and _wait(action.pause_ms / 1000.0, stop_event):
                    return
                continue
            if action.kind == "activity":
                if not dry_run:
                    drifting = action.activity == "mouse_drift"
                    dx, dy = action.activity_data if len(action.activity_data) == 2 else (0, 0)
                    if drifting and (dx or dy) and pyautogui is not None:
                        pyautogui.moveRel(dx, dy, duration=0.25)
                    # Always restore the cursor, even when the stop lands mid-glance.
                    if stopped() and drifting and pyautogui is not None and (dx or dy):
                        pyautogui.moveRel(-dx, -dy, duration=0.2)
                        return
                    interrupted = _wait(action.pause_ms / 1000.0, stop_event)
                    if drifting and (dx or dy) and pyautogui is not None:
                        pyautogui.moveRel(-dx, -dy, duration=0.2)
                    if interrupted:
                        return
                continue
            for stroke in action.strokes:
                if stopped():
                    return
                if not dry_run and _wait(stroke.delay_ms / 1000.0, stop_event):
                    return
                if not dry_run:
                    _send(stroke.key)
    finally:
        if recording and obs is not None:
            recording = False
            obs.stop()


def format_timeline(script: ReplayScript) -> str:
    """Human-readable timeline for ``--dry-run`` and log files."""
    lines: list[str] = []
    elapsed = 0
    for index, action in enumerate(script.actions, 1):
        if action.kind == "pause":
            elapsed += action.pause_ms
            lines.append(
                f"{index:>4}. pause {action.pause_ms:>5} ms  | {action.label}"
            )
        elif action.kind == "type":
            delay = sum(s.delay_ms for s in action.strokes)
            elapsed += delay
            preview = "".join(s.key for s in action.strokes if s.key != "\b")[:52]
            lines.append(
                f"{index:>4}. type {len(action.strokes):>4} keys {delay:>5} ms  | {preview}"
            )
        elif action.kind == "activity":
            elapsed += action.pause_ms
            lines.append(
                f"{index:>4}. act  {action.pause_ms:>5} ms  | {action.label}"
            )
        else:
            lines.append(f"{index:>4}. OBS  {action.control}")
    lines.append(
        f"      total {script.total_ms / 1000:.1f} s, {script.keystrokes} keystrokes, "
        f"{script.pauses} pauses, {script.activities} activities"
    )
    return "\n".join(lines)

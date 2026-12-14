"""Tests for the visual replay editor's pure layout and stop handling."""

from __future__ import annotations

import threading
import time
import unittest

from humanizer.replay import driver
from humanizer.replay.models import Action, ReplayScript, Stroke, ThinkingPlan, Thought
from humanizer.replay.driver import format_timeline
from humanizer.replay.script import compile_script, respeed_script
from humanizer.replay.visual import format_duration, layout, thought_rows, ticks


def _script() -> ReplayScript:
    plan = ThinkingPlan((
        Thought("Hi there.", "greet", "sentence", 0.4),
        Thought(" Done.", "close", "continuation", 0.1),
    ))
    return compile_script("Hi there. Done.", plan, seed=1, with_obs=True)


class VisualTests(unittest.TestCase):
    def test_layout_covers_full_width_in_order(self) -> None:
        script = _script()
        segments = layout(script, 600)
        self.assertEqual(len(segments), len(script.actions))
        self.assertAlmostEqual(segments[-1].x + segments[-1].width, 600, places=6)
        for before, after in zip(segments, segments[1:]):
            self.assertAlmostEqual(before.x + before.width, after.x, places=6)
        self.assertEqual([s.kind for s in segments][0], "control")
        self.assertEqual([s.kind for s in segments][-1], "control")
        self.assertEqual(sum(s.duration_ms for s in segments), script.total_ms)

    def test_zero_width_gives_no_segments(self) -> None:
        self.assertEqual(layout(_script(), 0), [])

    def test_ticks_span_the_total(self) -> None:
        marks = ticks(900, 17000, 5)
        self.assertEqual(len(marks), 5)
        self.assertAlmostEqual(marks[0].x, 0)
        self.assertAlmostEqual(marks[-1].x, 900)
        self.assertEqual(marks[0].label, "0ms")
        self.assertEqual(marks[-1].label, "17.0s")

    def test_respeed_keeps_timeline_and_dry_run_format(self) -> None:
        text = format_timeline(respeed_script(_script(), 2.0))
        self.assertIn("total", text)
        self.assertIn("OBS  record.start", text)
        self.assertIn("OBS  record.stop", text)

    def test_format_duration(self) -> None:
        self.assertEqual(format_duration(820), "820ms")
        self.assertEqual(format_duration(12400), "12.4s")
        self.assertEqual(format_duration(67000), "1:07")

    def test_thought_rows(self) -> None:
        rows = thought_rows(_script().plan)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][0], 1)
        self.assertEqual(rows[0][1], "sentence")
        self.assertEqual(rows[0][2], "0.40")
        self.assertEqual("".join(t.span for t in _script().plan.thoughts), "Hi there. Done.")

    def test_pre_set_stop_event_skips_all_actions(self) -> None:
        seen: list[int] = []
        stop = threading.Event()
        stop.set()
        driver.execute(
            _script(), dry_run=True, stop_event=stop,
            on_action=lambda i, a: seen.append(i),
        )
        self.assertEqual(seen, [])

    def test_stop_interrupts_a_long_pause(self) -> None:
        script = ReplayScript((
            Action("pause", "long", pause_ms=5000),
            Action("type", "never", strokes=(Stroke("x", 10),)),
        ), ThinkingPlan(()), seed=1, speed=1.0)
        stop = threading.Event()
        threading.Timer(0.03, stop.set).start()
        start = time.monotonic()
        driver.execute(script, dry_run=False, countdown=0, stop_event=stop)
        self.assertLess(time.monotonic() - start, 1.0)


class GuiSmokeTests(unittest.TestCase):
    def test_window_builds_and_compiles(self) -> None:
        try:
            import tkinter as tk
            from humanizer.replay.gui import ReplayApp
        except ImportError as exc:  # pragma: no cover - headless CI
            self.skipTest(f"tkinter unavailable: {exc}")
        try:
            root = tk.Tk()
        except tk.TclError as exc:  # pragma: no cover - headless CI
            self.skipTest(f"no display: {exc}")
        root.withdraw()
        try:
            app = ReplayApp(root, initial_text="Hello there. This is a test.")
            app._analyze()
            deadline = time.monotonic() + 5.0
            while app.script is None and time.monotonic() < deadline:
                root.update()
                time.sleep(0.01)
            self.assertIsNotNone(app.script)
            self.assertGreater(len(app.tree.get_children()), 0)
            self.assertGreater(len(app.segments), 0)
            root.update()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()

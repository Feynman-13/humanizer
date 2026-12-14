"""Tests for non-typing activity beats in the replay timeline. In-memory only."""

from __future__ import annotations

import random
import unittest
from pathlib import Path
from unittest.mock import patch

from humanizer.replay import compile_script, heuristic_plan, load_script, save_script, simulate_typing
from humanizer.replay import timing
from humanizer.replay.driver import execute, format_timeline
from humanizer.replay.models import Action, ReplayScript, ThinkingPlan
from humanizer.replay.visual import COLORS, layout

TEXT = (
    "First point came through clearly. Second point needed another look. "
    "Third point held up under scrutiny. Fourth point felt a little thin. "
    "Fifth point was backed by data. Sixth point contradicted the earlier chart. "
    "Seventh point required a caveat. Eighth point was easier to defend. "
    "Ninth point changed the conclusion. Tenth point settled the argument. "
    "Eleventh point raised a new question. Twelfth point answered it partly. "
    "Thirteenth point closed the loop. Fourteenth point left an open end."
)


class ActivityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.script = compile_script(TEXT, heuristic_plan(TEXT, seed=4), seed=4)

    def test_activity_schedule(self) -> None:
        kinds = [a.activity for a in self.script.actions if a.kind == "activity"]
        self.assertEqual(kinds.count("mouse_drift"), 2)
        self.assertEqual(kinds.count("glance"), 1)
        self.assertEqual(self.script.activities, 3)

    def test_activity_does_not_change_text(self) -> None:
        self.assertEqual(simulate_typing(self.script), TEXT)

    def test_activity_timing_bounds(self) -> None:
        rng = random.Random(9)
        for _ in range(20):
            self.assertGreaterEqual(timing.activity_pause("glance", rng), 900)
            self.assertLessEqual(timing.activity_pause("glance", rng), 2600)
            dx, dy = timing.mouse_drift(rng)
            self.assertLessEqual(abs(dx), 45)
            self.assertLessEqual(abs(dy), 45)
            self.assertGreaterEqual(dx * dx + dy * dy, 12 * 12 - 1)

    def test_roundtrip_keeps_activity_data(self) -> None:
        captured: dict[str, str] = {}

        def fake_write(self: Path, data: str, *args: object, **kwargs: object) -> int:
            captured["data"] = data
            return len(data)

        with patch.object(Path, "write_text", fake_write):
            save_script(self.script, "replay.json")
        with patch.object(Path, "read_text", lambda self, *a, **k: captured["data"]):
            loaded = load_script("replay.json")
        self.assertEqual(loaded.total_ms, self.script.total_ms)
        self.assertEqual(loaded.activities, 3)
        self.assertEqual(
            [a.activity_data for a in loaded.actions if a.activity == "mouse_drift"],
            [a.activity_data for a in self.script.actions if a.activity == "mouse_drift"],
        )
        self.assertEqual(simulate_typing(loaded), TEXT)

    def test_dry_run_visits_activities(self) -> None:
        seen: list[str] = []
        execute(self.script, dry_run=True, countdown=0, on_action=lambda i, a: seen.append(a.kind))
        self.assertEqual(seen.count("activity"), 3)

    def test_zero_ms_activity_pause_does_not_abort(self) -> None:
        script = ReplayScript((
            Action("activity", "zero glance", pause_ms=0, activity="glance"),
            Action("pause", "second beat", pause_ms=0),
        ), ThinkingPlan(()), seed=1, speed=1.0)
        seen: list[str] = []
        execute(
            script, dry_run=False, countdown=0,
            on_action=lambda i, a: seen.append(a.kind),
        )
        self.assertEqual(seen, ["activity", "pause"])

    def test_timeline_and_visual_include_activity(self) -> None:
        text = format_timeline(self.script)
        self.assertIn("act", text)
        self.assertIn("activities", text)
        segments = layout(self.script, 800)
        self.assertEqual(len(segments), len(self.script.actions))
        self.assertIn(COLORS["activity"], {s.color for s in segments})


if __name__ == "__main__":
    unittest.main()

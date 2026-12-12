"""Regression tests for replay logic found in the second code audit."""

from __future__ import annotations

import io
import contextlib
import unittest
from unittest.mock import MagicMock, patch

from humanizer.replay import cli as replay_cli
from humanizer.replay import driver, planner, script as script_mod
from humanizer.replay.models import ReplayScript, ThinkingPlan, Thought
from humanizer.replay.visual import layout


SAMPLE = "Hello, world. Again."
CHINESE = "第一句，这里有个细节；第二句。收尾。"


def _script() -> ReplayScript:
    plan = planner.heuristic_plan(SAMPLE, seed=3)
    return script_mod.compile_script(SAMPLE, plan, seed=3, with_obs=True)


class PlannerBoundaryTests(unittest.TestCase):
    def test_ascii_clause_and_sentence_boundaries(self) -> None:
        plan = planner.heuristic_plan(SAMPLE, seed=1)
        self.assertEqual("".join(t.span for t in plan.thoughts), SAMPLE)
        self.assertEqual(
            [t.boundary for t in plan.thoughts],
            ["paragraph", "clause", "sentence"],
        )

    def test_chinese_punctuation_splits_without_losing_text(self) -> None:
        plan = planner.heuristic_plan(CHINESE, seed=1)
        self.assertEqual("".join(t.span for t in plan.thoughts), CHINESE)
        self.assertGreaterEqual(len(plan.thoughts), 4)
        self.assertIn("clause", [t.boundary for t in plan.thoughts])
        self.assertIn("sentence", [t.boundary for t in plan.thoughts])


class TimelineMathTests(unittest.TestCase):
    def test_segment_positions_are_linear_in_time(self) -> None:
        script = _script()
        total = script.total_ms
        width = 640.0
        segments = layout(script, width)
        elapsed = 0
        for segment in segments:
            self.assertAlmostEqual(segment.x, elapsed / total * width, places=6)
            self.assertAlmostEqual(
                segment.width, segment.duration_ms / total * width, places=6
            )
            elapsed = segment.end_ms
        self.assertEqual(elapsed, total)


class ScriptUpdateTests(unittest.TestCase):
    def test_respeed_scales_delays_and_keeps_text(self) -> None:
        original = _script()
        faster = script_mod.respeed_script(original, 2.0)
        self.assertEqual(script_mod.simulate_typing(faster), SAMPLE)
        self.assertLess(
            abs(faster.total_ms - original.total_ms / 2), original.total_ms * 0.01
        )
        self.assertEqual(faster.speed, 2.0)

    def test_record_controls_are_added_once(self) -> None:
        plan = ThinkingPlan((Thought("Hi.", "greet", "sentence", 0.2),))
        bare = script_mod.compile_script("Hi.", plan, seed=1)
        fixed = script_mod.with_record_controls(bare)
        self.assertEqual(
            [a.control for a in fixed.actions if a.kind == "control"],
            ["record.start", "record.stop"],
        )
        self.assertIs(script_mod.with_record_controls(fixed), fixed)


class CliOptionTests(unittest.TestCase):
    def test_from_script_obs_and_speed_are_applied(self) -> None:
        plan = ThinkingPlan((Thought("A long enough sentence.", "write", "sentence", 0.3),))
        script = script_mod.compile_script("A long enough sentence.", plan, seed=1)
        captured: dict[str, ReplayScript] = {}
        with patch.object(script_mod, "load_script", return_value=script), \
             patch.object(replay_cli, "ObsController") as obs_cls, \
             patch.object(driver, "execute", side_effect=lambda s, **_: captured.setdefault("script", s)):
            obs_cls.return_value = MagicMock()
            with contextlib.redirect_stderr(io.StringIO()):
                rc = replay_cli.main(["--from-script", "s.json", "--obs", "--speed", "2.0"])
        self.assertEqual(rc, 0)
        replay = captured["script"]
        self.assertEqual(replay.speed, 2.0)
        self.assertEqual(
            [a.control for a in replay.actions if a.kind == "control"],
            ["record.start", "record.stop"],
        )
        obs_cls.return_value.connect.assert_called_once()
        obs_cls.return_value.close.assert_called_once()

    def test_non_positive_speed_is_rejected(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()) as err:
            rc = replay_cli.main(["--from-script", "s.json", "--speed", "0"])
        self.assertEqual(rc, 2)
        self.assertIn("greater than zero", err.getvalue())


if __name__ == "__main__":
    unittest.main()

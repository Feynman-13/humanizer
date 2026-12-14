"""Regression tests for replay logic found in the second code audit."""

from __future__ import annotations

import io
import contextlib
import sys
import threading
import time
import unittest
from dataclasses import replace
from unittest.mock import MagicMock, patch

from humanizer.replay import cli as replay_cli
from humanizer.replay import driver, planner, script as script_mod
from humanizer.replay.models import Action, ReplayScript, Stroke, ThinkingPlan, Thought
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

    def test_respeed_matches_fresh_compile_for_several_speeds(self) -> None:
        original = _script()
        text = "".join(t.span for t in original.plan.thoughts)
        with_obs = any(
            a.kind == "control" and a.control == "record.start"
            for a in original.actions
        )
        for speed in (0.5, 1.0, 1.5, 2.0, 3.0):
            with self.subTest(speed=speed):
                expected = script_mod.compile_script(
                    text, original.plan, seed=original.seed,
                    speed=speed, with_obs=with_obs,
                )
                actual = script_mod.respeed_script(original, speed)
                self.assertEqual(actual, expected)
                self.assertEqual(actual.speed, speed)
                self.assertEqual(script_mod.simulate_typing(actual), SAMPLE)

    def test_respeed_twice_matches_fresh_compile(self) -> None:
        original = _script()
        actual = script_mod.respeed_script(
            script_mod.respeed_script(original, 1.7), 2.3
        )
        text = "".join(t.span for t in original.plan.thoughts)
        expected = script_mod.compile_script(
            text, original.plan, seed=original.seed, speed=2.3, with_obs=True
        )
        self.assertEqual(actual, expected)

    def test_record_controls_normalised_to_one_pair(self) -> None:
        plan = ThinkingPlan((Thought("Hi.", "greet", "sentence", 0.2),))
        bare = script_mod.compile_script("Hi.", plan, seed=1)
        fixed = script_mod.with_record_controls(bare)
        self.assertEqual(
            [a.control for a in fixed.actions if a.kind == "control"],
            ["record.start", "record.stop"],
        )
        self.assertEqual(fixed.actions[0].control, "record.start")
        self.assertEqual(fixed.actions[-1].control, "record.stop")
        self.assertEqual(script_mod.with_record_controls(fixed), fixed)

    def test_record_controls_strip_stray_and_duplicate_controls(self) -> None:
        plan = ThinkingPlan((Thought("Hi.", "greet", "sentence", 0.2),))
        bare = script_mod.compile_script("Hi.", plan, seed=1)
        messy = replace(
            bare,
            actions=(
                Action("control", "extra start", control="record.start"),
                *bare.actions,
                Action("control", "extra stop", control="record.stop"),
                Action("control", "unknown", control="something.else"),
            ),
        )
        fixed = script_mod.with_record_controls(messy)
        self.assertEqual(
            [a.control for a in fixed.actions if a.kind == "control"],
            ["record.start", "record.stop"],
        )
        self.assertEqual(fixed, script_mod.with_record_controls(bare))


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


class DriverSafetyTests(unittest.TestCase):
    def test_zero_delay_strokes_are_sent_without_stop_event(self) -> None:
        script = ReplayScript(
            (Action("type", "zero", strokes=(Stroke("a", 0), Stroke("b", 0))),),
            ThinkingPlan(()), seed=1, speed=1.0,
        )
        sent: list[str] = []
        with patch.object(driver, "_send", side_effect=sent.append):
            driver.execute(script, countdown=0, dry_run=False)
        self.assertEqual(sent, ["a", "b"])

    def test_zero_delay_strokes_respect_a_set_stop_event(self) -> None:
        script = ReplayScript(
            (Action("type", "zero", strokes=(Stroke("a", 0),)),),
            ThinkingPlan(()), seed=1, speed=1.0,
        )
        stop = threading.Event()
        stop.set()
        with patch.object(driver, "_send") as send:
            driver.execute(script, countdown=0, dry_run=False, stop_event=stop)
        send.assert_not_called()

    def test_obs_stops_when_stop_event_interrupts(self) -> None:
        script = ReplayScript((
            Action("control", "start", control="record.start"),
            Action("pause", "long", pause_ms=5000),
            Action("control", "stop", control="record.stop"),
            Action("type", "never", strokes=(Stroke("x", 10),)),
        ), ThinkingPlan(()), seed=1, speed=1.0)
        obs = MagicMock()
        stop = threading.Event()
        threading.Timer(0.03, stop.set).start()
        start = time.monotonic()
        with patch.object(driver, "_send") as send:
            driver.execute(script, countdown=0, dry_run=False, obs=obs, stop_event=stop)
        self.assertLess(time.monotonic() - start, 1.0)
        obs.start.assert_called_once_with()
        obs.stop.assert_called_once_with()
        send.assert_not_called()

    def test_obs_stops_on_exception_and_does_not_double_stop(self) -> None:
        script = ReplayScript((
            Action("control", "start", control="record.start"),
            Action("type", "boom", strokes=(Stroke("x", 0),)),
            Action("control", "stop", control="record.stop"),
        ), ThinkingPlan(()), seed=1, speed=1.0)
        obs = MagicMock()

        def boom(index: int, action: Action) -> None:
            if action.kind == "type":
                raise ValueError("injected")

        with patch.object(driver, "_send") as send:
            with self.assertRaisesRegex(ValueError, "injected"):
                driver.execute(
                    script, countdown=0, dry_run=False, obs=obs, on_action=boom
                )
        obs.start.assert_called_once_with()
        obs.stop.assert_called_once_with()
        send.assert_not_called()

    def test_obs_stop_action_stops_exactly_once(self) -> None:
        script = ReplayScript((
            Action("control", "start", control="record.start"),
            Action("type", "ok", strokes=(Stroke("x", 0),)),
            Action("control", "stop", control="record.stop"),
        ), ThinkingPlan(()), seed=1, speed=1.0)
        obs = MagicMock()
        with patch.object(driver, "_send"):
            driver.execute(script, countdown=0, dry_run=False, obs=obs)
        obs.start.assert_called_once_with()
        obs.stop.assert_called_once_with()

    def test_dry_run_does_not_touch_obs(self) -> None:
        obs = MagicMock()
        driver.execute(_script(), countdown=0, dry_run=True, obs=obs)
        obs.start.assert_not_called()
        obs.stop.assert_not_called()

    def test_focus_failure_raises_runtime_error(self) -> None:
        with patch.object(driver, "focus_window", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "could not focus"):
                driver.execute(_script(), countdown=0, focus_title="Word")


class CliSafetyTests(unittest.TestCase):
    def test_cli_reports_focus_failure_as_error_and_exit_2(self) -> None:
        script = _script()
        with patch.object(script_mod, "load_script", return_value=script), \
             patch.object(driver, "focus_window", return_value=False):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                rc = replay_cli.main([
                    "--from-script", "s.json", "--countdown", "0",
                    "--focus-title", "Word",
                ])
        self.assertEqual(rc, 2)
        self.assertIn("could not focus", err.getvalue())

    def test_non_ascii_preflight_requires_pyperclip(self) -> None:
        text = "你好。"
        script = script_mod.compile_script(
            text, planner.heuristic_plan(text, seed=1), seed=1
        )
        with patch.object(script_mod, "load_script", return_value=script), \
             patch.dict(sys.modules, {"pyperclip": None}), \
             patch.object(driver, "execute") as execute:
            with contextlib.redirect_stderr(io.StringIO()) as err:
                rc = replay_cli.main(["--from-script", "s.json", "--countdown", "0"])
        self.assertEqual(rc, 2)
        self.assertIn("pip install pyperclip", err.getvalue())
        execute.assert_not_called()

    def test_non_ascii_preflight_passes_when_pyperclip_present(self) -> None:
        text = "你好。"
        script = script_mod.compile_script(
            text, planner.heuristic_plan(text, seed=1), seed=1
        )
        with patch.object(script_mod, "load_script", return_value=script), \
             patch.dict(sys.modules, {"pyperclip": MagicMock()}), \
             patch.object(driver, "execute") as execute:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = replay_cli.main(["--from-script", "s.json", "--countdown", "0"])
        self.assertEqual(rc, 0)
        execute.assert_called_once()

    def test_ascii_script_does_not_require_pyperclip(self) -> None:
        with patch.object(script_mod, "load_script", return_value=_script()), \
             patch.dict(sys.modules, {"pyperclip": None}), \
             patch.object(driver, "execute") as execute:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = replay_cli.main(["--from-script", "s.json", "--countdown", "0"])
        self.assertEqual(rc, 0)
        execute.assert_called_once()


if __name__ == "__main__":
    unittest.main()

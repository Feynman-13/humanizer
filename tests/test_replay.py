"""Tests for the writing-replay forger. Pure in-memory: no network, no disk."""

from __future__ import annotations

import contextlib
import io
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from humanizer.replay import (
    ObsController,
    compile_script,
    format_timeline,
    heuristic_plan,
    load_script,
    plan_thinking,
    save_script,
    simulate_typing,
)
from humanizer.replay import timing
from humanizer.replay.cli import main as replay_main

SAMPLE = (
    "The result was unexpected. We ran the test again, and the numbers held.\n\n"
    "Maybe the model was right after all? The figure is 47.2 percent, not 42."
)


class ReplayTests(unittest.TestCase):
    def test_heuristic_plan_reconstructs_source(self) -> None:
        plan = heuristic_plan(SAMPLE, seed=1)
        self.assertEqual("".join(t.span for t in plan.thoughts), SAMPLE)
        self.assertGreater(len(plan.thoughts), 3)
        self.assertTrue(all(0.0 <= t.hesitation <= 1.0 for t in plan.thoughts))
        self.assertTrue(any(t.revise for t in plan.thoughts))

    def test_script_is_deterministic_from_seed(self) -> None:
        plan = heuristic_plan(SAMPLE, seed=3)
        a = compile_script(SAMPLE, plan, seed=11)
        b = compile_script(SAMPLE, plan, seed=11)
        self.assertEqual(
            [(s.key, s.delay_ms) for a_ in a.actions for s in a_.strokes],
            [(s.key, s.delay_ms) for b_ in b.actions for s in b_.strokes],
        )
        self.assertEqual(a.total_ms, b.total_ms)

    def test_typing_simulation_lands_on_original_text(self) -> None:
        for seed in range(8):
            plan = heuristic_plan(SAMPLE, seed=seed)
            replay = compile_script(SAMPLE, plan, seed=seed)
            self.assertEqual(
                simulate_typing(replay), SAMPLE,
                f"seed {seed} did not reproduce the source",
            )

    def test_revision_generates_backspaces(self) -> None:
        plan = heuristic_plan(SAMPLE, seed=1)
        replay = compile_script(SAMPLE, plan, seed=1)
        self.assertTrue(
            any("\b" in [s.key for s in a.strokes]
                for a in replay.actions if a.kind == "type")
        )

    def test_timing_bounds(self) -> None:
        rng = random.Random(1)
        delays = timing.stroke_delays("Hello, world 42!", rng)
        self.assertEqual(len(delays), len("Hello, world 42!"))
        self.assertTrue(all(35 <= d <= 700 for d in delays))
        self.assertGreaterEqual(timing.pause_delay("paragraph", 1.0, rng), 60)
        self.assertIsNone(timing.revision_point("a an to I", rng))

    def test_save_and_load_roundtrip(self) -> None:
        plan = heuristic_plan(SAMPLE, seed=5)
        replay = compile_script(SAMPLE, plan, seed=5, with_obs=True)
        captured: dict[str, str] = {}

        def fake_write(self: Path, data: str, *args: object, **kwargs: object) -> int:
            captured["data"] = data
            return len(data)

        with patch.object(Path, "write_text", fake_write):
            save_script(replay, "replay.json")
        with patch.object(Path, "read_text", lambda self, *a, **k: captured["data"]):
            loaded = load_script("replay.json")
        self.assertEqual(loaded.total_ms, replay.total_ms)
        self.assertEqual(simulate_typing(loaded), SAMPLE)
        self.assertEqual(loaded.actions[0].control, "record.start")
        self.assertEqual(loaded.actions[-1].control, "record.stop")

    def test_obs_auth_signature(self) -> None:
        sig = ObsController.auth_signature("pass", "salt", "challenge")
        self.assertEqual(len(sig), 44)
        self.assertEqual(sig, ObsController.auth_signature("pass", "salt", "challenge"))
        self.assertNotEqual(sig, ObsController.auth_signature("other", "salt", "challenge"))

    def test_plan_thinking_falls_back_without_key(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            plan = plan_thinking(SAMPLE, use_llm=True, seed=2)
        self.assertEqual(plan.source, "heuristic")
        self.assertEqual("".join(t.span for t in plan.thoughts), SAMPLE)

    def test_dry_run_cli(self) -> None:
        buf = io.StringIO()
        with patch.object(Path, "read_text", return_value=SAMPLE):
            with contextlib.redirect_stdout(buf):
                rc = replay_main(["essay.txt", "--dry-run", "--seed", "1"])
        self.assertEqual(rc, 0)
        self.assertIn("total", buf.getvalue())
        self.assertIn(
            "total",
            format_timeline(
                compile_script(SAMPLE, heuristic_plan(SAMPLE, seed=1), seed=1)
            ),
        )


class LoadScriptValidationTests(unittest.TestCase):
    def _load(self, payload: object) -> None:
        with patch.object(Path, "read_text", return_value=json.dumps(payload)):
            load_script("broken.json")

    def test_top_level_and_required_lists(self) -> None:
        bad = (
            [], 42, "text", {},
            {"thoughts": []},
            {"actions": []},
            {"thoughts": {}, "actions": []},
            {"thoughts": [], "actions": {}},
        )
        for payload in bad:
            with self.subTest(payload=payload):
                with self.assertRaisesRegex(ValueError, "invalid script JSON"):
                    self._load(payload)

    def test_thought_fields_validated(self) -> None:
        good = {
            "span": "Hi.", "intent": "greet",
            "boundary": "sentence", "hesitation": 0.2,
        }
        bad: list[dict] = []
        for field in ("span", "intent", "boundary", "hesitation"):
            item = dict(good)
            del item[field]
            bad.append(item)
        bad.extend((
            {**good, "span": 7},
            {**good, "boundary": "unknown"},
            {**good, "hesitation": "slow"},
            {**good, "revise": "yes"},
            "not an object",
        ))
        for item in bad:
            with self.subTest(item=item):
                with self.assertRaisesRegex(ValueError, "invalid script JSON"):
                    self._load({"thoughts": [item], "actions": []})

    def test_action_fields_validated(self) -> None:
        bad_actions = (
            "not an object",
            {"kind": "bogus"},
            {"kind": "type", "strokes": {}},
            {"kind": "type", "strokes": [{"key": "a"}]},
            {"kind": "type", "strokes": [{"key": 1, "delay_ms": 10}]},
            {"kind": "type", "strokes": [{"key": "a", "delay_ms": "10"}]},
            {"kind": "pause", "pause_ms": "5"},
            {"kind": "control", "control": 3},
            {"kind": "activity", "activity_data": {}},
        )
        for action in bad_actions:
            with self.subTest(action=action):
                with self.assertRaisesRegex(ValueError, "invalid script JSON"):
                    self._load({"thoughts": [], "actions": [action]})

    def test_metadata_validated(self) -> None:
        base = {"thoughts": [], "actions": []}
        bad = (
            {**base, "seed": "7"},
            {**base, "speed": "fast"},
            {**base, "speed": 0},
            {**base, "source": 1},
        )
        for payload in bad:
            with self.subTest(payload=payload):
                with self.assertRaisesRegex(ValueError, "invalid script JSON"):
                    self._load(payload)

    def test_malformed_json_raises_value_error(self) -> None:
        with patch.object(Path, "read_text", return_value="{not json"):
            with self.assertRaises(ValueError):
                load_script("broken.json")

    def test_cli_reports_invalid_script_as_error_and_exit_2(self) -> None:
        with patch.object(Path, "read_text", return_value='{"thoughts": []}'):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                rc = replay_main(["--from-script", "broken.json"])
        self.assertEqual(rc, 2)
        self.assertIn("invalid script JSON", err.getvalue())


if __name__ == "__main__":
    unittest.main()

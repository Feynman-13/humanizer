"""Regression tests for GUI responsiveness and typing edge cases."""

from __future__ import annotations

import sys
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

from humanizer.replay import driver
from humanizer.replay.gui import ReplayApp, options_match, parse_countdown
from humanizer.replay.script import compile_script
from humanizer.replay.planner import heuristic_plan

TEXT = "One short sentence. Another short sentence."


class OptionTests(unittest.TestCase):
    def test_parse_countdown_accepts_valid_values(self) -> None:
        self.assertEqual(parse_countdown("3"), 3)
        self.assertEqual(parse_countdown(0), 0)
        self.assertEqual(parse_countdown(" 12 "), 12)
        self.assertEqual(parse_countdown(99), 30)
        self.assertEqual(parse_countdown(-4), 0)

    def test_parse_countdown_falls_back_on_garbage(self) -> None:
        self.assertEqual(parse_countdown("soon"), 3)
        self.assertEqual(parse_countdown(None), 3)

    def test_options_match_tracks_seed_speed_and_obs(self) -> None:
        plan = heuristic_plan(TEXT, seed=1)
        plain = compile_script(TEXT, plan, seed=1, speed=1.0, with_obs=False)
        with_obs = compile_script(TEXT, plan, seed=1, speed=1.0, with_obs=True)
        self.assertTrue(options_match(plain, 1, 1.0, False))
        self.assertFalse(options_match(plain, 2, 1.0, False))
        self.assertFalse(options_match(plain, 1, 2.0, False))
        self.assertFalse(options_match(plain, 1, 1.0, True))
        self.assertTrue(options_match(with_obs, 1, 1.0, True))


class SendTests(unittest.TestCase):
    def test_non_ascii_uses_clipboard_fallback(self) -> None:
        fake_gui = MagicMock()
        fake_clipboard = MagicMock()
        with patch.object(driver, "pyautogui", fake_gui), patch.dict(
            sys.modules, {"pyperclip": fake_clipboard}
        ):
            driver._send("中")
        fake_clipboard.copy.assert_called_once_with("中")
        fake_gui.hotkey.assert_called_once_with("ctrl", "v")
        fake_gui.write.assert_not_called()

    def test_ascii_still_uses_write(self) -> None:
        fake_gui = MagicMock()
        with patch.object(driver, "pyautogui", fake_gui):
            driver._send("a")
        fake_gui.write.assert_called_once_with("a")


class GuiSmokeTests(unittest.TestCase):
    def test_text_preloads_once(self) -> None:
        try:
            root = tk.Tk()
        except tk.TclError as exc:  # pragma: no cover - no display in CI
            self.skipTest(f"no display: {exc}")
        root.withdraw()
        try:
            app = ReplayApp(root, initial_text=TEXT)
            self.assertEqual(app.text.get("1.0", "end-1c"), TEXT)
            self.assertFalse(app.text.edit_modified())
            self.assertFalse(app.analyzing)
            root.update()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()

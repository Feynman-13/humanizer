from __future__ import annotations

import unittest
from unittest import mock

from humanizer import platform as plat


class TestPlatform(unittest.TestCase):
    def test_paste_keys_match_platform(self) -> None:
        with mock.patch.object(plat, "IS_MACOS", True):
            self.assertEqual(plat.paste_keys(), ("command", "v"))
        with mock.patch.object(plat, "IS_MACOS", False):
            self.assertEqual(plat.paste_keys(), ("ctrl", "v"))

    def test_empty_title_is_rejected(self) -> None:
        self.assertFalse(plat.focus_window(""))

    def test_macos_focus_escapes_quotes_and_checks_true(self) -> None:
        result = mock.Mock(returncode=0, stdout=b"true\n", stderr=b"")
        with (
            mock.patch.object(plat, "IS_MACOS", True),
            mock.patch.object(plat, "IS_WINDOWS", False),
            mock.patch.object(plat.subprocess, "run", return_value=result) as run,
        ):
            self.assertTrue(plat.focus_window('Word "Doc"'))
        args = run.call_args.args[0]
        self.assertEqual(args[:2], ["osascript", "-e"])
        self.assertIn('contains "Word \\"Doc\\""', args[2])

    def test_macos_focus_fails_on_non_true_output(self) -> None:
        result = mock.Mock(returncode=0, stdout=b"false\n", stderr=b"")
        with (
            mock.patch.object(plat, "IS_MACOS", True),
            mock.patch.object(plat, "IS_WINDOWS", False),
            mock.patch.object(plat.subprocess, "run", return_value=result),
        ):
            self.assertFalse(plat.focus_window("Word"))


if __name__ == "__main__":
    unittest.main()

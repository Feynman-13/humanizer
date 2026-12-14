"""End-to-end engine, span-protection and CLI integration tests."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from humanizer import HumanizeConfig, humanize, simulate_detectors
from humanizer import cli
from humanizer.cli import main
from humanizer.engine import _protect

AI_TEXT = (
    "Additionally, it is important to note that artificial intelligence has "
    "the potential to fundamentally transform the way we work. Furthermore, "
    "organizations must leverage robust tools in order to navigate the "
    "complexities of a rapidly changing landscape. However, the implementation "
    "of such systems is not without significant challenges. In conclusion, a "
    "comprehensive approach is crucial for sustained success."
)


class TestEngine(unittest.TestCase):
    def test_risk_drops_after_rewrite(self) -> None:
        result = humanize(AI_TEXT, HumanizeConfig(intensity=0.95, seed=11))
        self.assertLess(result.rewritten.risk, result.original.risk)
        self.assertGreater(result.rewritten.burstiness, result.original.burstiness)
        self.assertGreater(result.applied.get("lexical", 0), 0)
        self.assertGreater(len(result.text), 50)

    def test_same_seed_is_reproducible(self) -> None:
        cfg = HumanizeConfig(intensity=0.8, seed=42)
        self.assertEqual(humanize(AI_TEXT, cfg).text, humanize(AI_TEXT, cfg).text)

    def test_zero_intensity_changes_almost_nothing(self) -> None:
        text = "This is a short, neutral sentence about an ordinary subject."
        result = humanize(text, HumanizeConfig(intensity=0.0, opinions=False))
        self.assertEqual(result.text, text)

    def test_code_links_and_urls_survive(self) -> None:
        text = (
            "Additionally, the pipeline is robust. "
            "```python\nprint('do not touch this')\n``` "
            "See https://example.com/a?b=1 and [the docs](https://docs.dev/x)."
        )
        out = humanize(text, HumanizeConfig(intensity=1.0, seed=3)).text
        self.assertIn("print('do not touch this')", out)
        self.assertIn("https://example.com/a?b=1", out)
        self.assertIn("[the docs](https://docs.dev/x)", out)

    def test_custom_protected_pattern(self) -> None:
        text = "Additionally, ticket PROD-4471 is crucial for the release."
        cfg = HumanizeConfig(
            intensity=1.0, opinions=False, protected_patterns=[r"PROD-\d+"]
        )
        self.assertIn("PROD-4471", humanize(text, cfg).text)

    def test_nested_placeholders_are_restored(self) -> None:
        text = "Additionally, `code` and H0 are untouched."
        cfg = HumanizeConfig(
            intensity=1.0, opinions=False, protected_patterns=[r"H\d+"]
        )
        out = humanize(text, cfg).text
        self.assertIn("`code`", out)
        self.assertIn("H0", out)
        self.assertNotIn("\x00", out)

    def test_clean_runs_before_restore_preserves_code(self) -> None:
        text = (
            "Additionally, here is some code.\n\n"
            "```python\n"
            "    indented = True\n"
            "```\n\n"
            "Use `x  =  1,  y` here. Additionally, that is all."
        )
        out = humanize(text, HumanizeConfig(intensity=1.0, seed=5)).text
        # Whitespace inside protected spans survives byte-for-byte.
        self.assertIn("    indented = True", out)
        self.assertIn("`x  =  1,  y`", out)
        # Surrounding prose still gets rewritten/cleaned.
        self.assertNotIn("Additionally", out)

    def test_url_placeholder_leaves_trailing_punctuation_visible(self) -> None:
        hidden, store = _protect("See https://example.com/x.", HumanizeConfig())
        self.assertTrue(any(value == "https://example.com/x" for value in store.values()))
        self.assertTrue(hidden.endswith("."))
        self.assertNotIn("https://example.com/x.", hidden)

    def test_url_trailing_punctuation_round_trips(self) -> None:
        text = "Additionally, visit https://example.com/docs. It really helps."
        out = humanize(text, HumanizeConfig(intensity=1.0, seed=17)).text
        self.assertIn("https://example.com/docs.", out)

    def test_detector_estimates_are_bounded(self) -> None:
        estimates = simulate_detectors(humanize(AI_TEXT).text)
        self.assertEqual(len(estimates), 3)
        for item in estimates:
            self.assertTrue(0.0 <= item.probability <= 100.0)
            self.assertIn(item.verdict, {"low", "medium", "high"})


class TestCli(unittest.TestCase):
    def test_score_mode(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "in.txt"
            path.write_text(AI_TEXT, encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(["--score", str(path)])
            self.assertEqual(code, 0)
            self.assertIn("risk=", out.getvalue())
            self.assertIn("words=", out.getvalue())

    def test_rewrite_to_file_with_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / "in.txt"
            dst = Path(folder) / "out.txt"
            src.write_text(AI_TEXT, encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main([str(src), "-o", str(dst), "--json", "--seed", "9"])
            self.assertEqual(code, 0)
            report = json.loads(err.getvalue())
            self.assertLess(report["after"]["risk"], report["before"]["risk"])
            self.assertGreater(len(dst.read_text(encoding="utf-8")), 0)

    def test_force_utf8_covers_all_three_streams(self) -> None:
        from unittest.mock import Mock, patch

        streams = {name: Mock() for name in ("stdin", "stdout", "stderr")}
        with patch.object(sys, "stdin", streams["stdin"]), \
             patch.object(sys, "stdout", streams["stdout"]), \
             patch.object(sys, "stderr", streams["stderr"]):
            cli._force_utf8()
        for stream in streams.values():
            stream.reconfigure.assert_called_once_with(
                encoding="utf-8", errors="replace"
            )

    def test_invalid_utf8_file_reports_error(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.txt"
            path.write_bytes(b"\xff\xfe not valid utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main([str(path)])
            self.assertEqual(code, 2)
            self.assertIn("error:", err.getvalue())

    def test_llm_without_key_fails_clearly(self) -> None:
        import os
        from unittest.mock import patch

        from humanizer import llm

        with patch.dict(os.environ, {"HUMANIZER_API_KEY": ""}, clear=False):
            with self.assertRaises(RuntimeError) as ctx:
                llm.llm_rewrite("some text", api_key="")
        self.assertIn("HUMANIZER_API_KEY", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

"""Unit tests for each individual rewrite transform."""

import random
import unittest
from types import SimpleNamespace

from humanizer.transforms import (
    _split_sentences,
    contract,
    inject_voice,
    replace_ai_phrases,
    shape_rhythm,
    vary_punctuation,
)


def always() -> SimpleNamespace:
    """RNG stub: always take the branch, always pick the first option."""
    return SimpleNamespace(random=lambda: 0.0, choice=lambda seq: seq[0])


def never() -> SimpleNamespace:
    """RNG stub: never take a branch, so transforms only reshape structure."""
    return SimpleNamespace(random=lambda: 2.0, choice=lambda seq: seq[0])


class TestLexicalTransforms(unittest.TestCase):
    def test_ai_phrases_are_replaced_and_case_preserved(self) -> None:
        text = "Additionally, the tool is crucial. However, it works."
        out, count = replace_ai_phrases(text, always(), 1.0)
        self.assertGreaterEqual(count, 3)
        self.assertNotIn("Additionally", out)
        self.assertNotIn("crucial", out.lower())
        self.assertEqual(out[0], "A")  # capitalisation copied from source

    def test_zero_probability_is_a_noop(self) -> None:
        text = "Furthermore, this is significant."
        out, count = replace_ai_phrases(text, random.Random(1), 0.0)
        self.assertEqual((out, count), (text, 0))

    def test_contractions(self) -> None:
        out, count = contract("It is clear that we do not know.", always(), 1.0)
        self.assertIn("It's", out)
        self.assertIn("don't", out)
        self.assertEqual(count, 2)


class TestRhythmTransforms(unittest.TestCase):
    def test_long_sentence_is_split(self) -> None:
        long_one = (
            "The system processes incoming records, validates each field against "
            "the schema, writes the cleaned rows to the warehouse, emits a "
            "summary metric, and notifies the owning team when anything looks "
            "off, which happens more often than anybody expected."
        )
        out, count = shape_rhythm(long_one, always(), 1.0, 1.0)
        self.assertGreaterEqual(count, 1)
        self.assertGreater(out.count(". "), long_one.count(". "))

    def test_two_short_sentences_can_merge(self) -> None:
        out, count = shape_rhythm("He left. She stayed.", always(), 1.0, 1.0)
        self.assertEqual(count, 1)
        self.assertEqual(out.count("."), 1)
        self.assertIn(",", out)

    def test_single_sentence_is_untouched(self) -> None:
        text = "One lonely sentence with several words."
        out, count = shape_rhythm(text, random.Random(0), 1.0)
        self.assertEqual(out, text)
        self.assertEqual(count, 0)

    def test_zero_eagerness_is_a_noop(self) -> None:
        text = "First sentence here.  Second sentence here."
        out, count = shape_rhythm(text, always(), 0.0, 1.0)
        self.assertEqual((out, count), (text, 0))

    def test_inter_sentence_whitespace_is_preserved(self) -> None:
        text = "First sentence here.  Second sentence here.\nThird sentence here."
        out, count = shape_rhythm(text, never(), 1.0, 1.0)
        self.assertEqual((out, count), (text, 0))

    def test_abbreviation_fragments_merge_into_next(self) -> None:
        text = "Dr. Smith met Mr. Jones at St. Mary's. It went well."
        sentences, separators = _split_sentences(text)
        self.assertEqual(len(sentences), 2)
        self.assertIn("Dr. Smith met Mr. Jones at St. Mary's.", sentences)
        self.assertIn("It went well.", sentences)
        self.assertEqual("".join(s + sep for s, sep in zip(sentences, separators)), text)


class TestStyleTransforms(unittest.TestCase):
    def test_voice_can_be_disabled(self) -> None:
        text = (
            "This is a fairly long sentence about a complicated and interesting "
            "subject that deserves a careful look, because the details turn out "
            "to matter far more than anyone expected when the project started."
        )
        out, count = inject_voice(text, always(), 1.0, opinions=False)
        self.assertEqual((out, count), (text, 0))

    def test_voice_injects_a_marker(self) -> None:
        text = (
            "This is a fairly long sentence about a complicated and interesting "
            "subject that deserves a careful look, because the details turn out "
            "to matter far more than anyone expected when the project started."
        )
        out, count = inject_voice(text, always(), 1.0, opinions=True)
        self.assertGreater(count, 0)
        self.assertIn("My take on it:", out)

    def test_marker_lowercases_body_first_char(self) -> None:
        text = (
            "This is a fairly long sentence about a complicated and interesting "
            "subject that deserves a careful look, because the details turn out "
            "to matter far more than anyone expected when the project started."
        )
        rng = SimpleNamespace(
            random=lambda: 0.0,
            choice=lambda seq: "I'd argue" if "I'd argue" in seq else seq[0],
        )
        out, count = inject_voice(text, rng, 1.0, opinions=True)
        self.assertGreater(count, 0)
        self.assertIn("I'd argue this is", out)
        self.assertNotIn("I'd argue This is", out)

    def test_hedge_count_reflects_actual_substitution(self) -> None:
        base = (
            "This is a long sentence with several ordinary words that go on "
            "describing a subject in a plain and unremarkable way for a while."
        )
        with_very = base.replace("ordinary", "very ordinary")
        out, with_count = inject_voice(with_very, always(), 1.0, opinions=True)
        _, without_count = inject_voice(base, always(), 1.0, opinions=True)
        self.assertIn("pretty much", out)
        self.assertNotIn("very", out)
        self.assertEqual(with_count - without_count, 1)

    def test_voice_keeps_abbreviations_intact(self) -> None:
        text = (
            "Dr. Smith reviewed the file. Mr. Jones approved it after a long "
            "and careful discussion of all the relevant details."
        )
        out, count = inject_voice(text, always(), 1.0, opinions=True)
        self.assertGreater(count, 0)
        self.assertIn("Dr. Smith", out)
        self.assertIn("Mr. Jones", out)

    def test_punctuation_varies(self) -> None:
        text = "First sentence ends here. Second sentence ends there. Third one stays."
        out, count = vary_punctuation(text, always(), 1.0)
        self.assertGreater(count, 0)
        self.assertNotEqual(out, text)


if __name__ == "__main__":
    unittest.main()

"""Detector-signal proxy tests."""

import unittest

from humanizer.metrics import (
    burstiness,
    measure,
    perplexity_proxy,
    risk_from,
    sentence_lengths,
    split_sentences,
    verdict,
    words,
)

AI_TEXT = (
    "Additionally, it is important to note that artificial intelligence has "
    "the potential to fundamentally transform the way we work. Furthermore, "
    "organizations must leverage robust tools in order to navigate the "
    "complexities of a rapidly changing landscape. However, the implementation "
    "of such systems is not without significant challenges. In conclusion, a "
    "comprehensive approach is crucial for sustained success."
)

HUMAN_TEXT = (
    "I mean, nobody really saw it coming. The thing is, these systems are "
    "already rewriting how whole teams work — quietly, one Tuesday at a time, "
    "while everyone's still arguing about the rollout. And sure, there's "
    "friction. There's always friction. But dig into the actual numbers and the "
    "picture gets messier, and honestly a lot more interesting, than the vendor "
    "decks let on."
)


class TestTokenisation(unittest.TestCase):
    def test_words_keeps_numbers_and_contractions(self) -> None:
        self.assertEqual(
            words("It's 2026. We've shipped 3.5 versions."),
            ["it's", "2026", "we've", "shipped", "3.5", "versions"],
        )

    def test_split_sentences_handles_both_scripts(self) -> None:
        text = "First sentence. Second sentence! 第三句？\n\nNew paragraph."
        self.assertEqual(len(split_sentences(text)), 4)
        self.assertEqual(sentence_lengths("One two three. Four."), [3, 1])


class TestSignals(unittest.TestCase):
    def test_ai_text_scores_lower_on_both_signals(self) -> None:
        self.assertLess(perplexity_proxy(AI_TEXT), perplexity_proxy(HUMAN_TEXT))
        self.assertLess(burstiness(AI_TEXT), burstiness(HUMAN_TEXT))

    def test_uniform_sentences_have_low_burstiness(self) -> None:
        uniform = " ".join(["one two three four five six."] * 6)
        mixed = "Short. " + "one two three four five six seven eight nine ten " * 3 + "End."
        self.assertLess(burstiness(uniform), burstiness(mixed))

    def test_risk_and_verdict_bands(self) -> None:
        self.assertEqual(risk_from(1.0, 1.0), 0.0)
        self.assertEqual(risk_from(0.0, 0.0), 100.0)
        self.assertEqual(verdict(70), "high")
        self.assertEqual(verdict(45), "medium")
        self.assertEqual(verdict(20), "low")

    def test_measure_returns_consistent_snapshot(self) -> None:
        m = measure(AI_TEXT)
        self.assertGreater(m.word_count, 40)
        self.assertGreaterEqual(m.sentence_count, 4)
        self.assertTrue(0.0 <= m.risk <= 100.0)
        self.assertEqual(m.as_dict()["risk"], m.risk)


if __name__ == "__main__":
    unittest.main()

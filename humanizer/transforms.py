"""Individual rewrite transforms.

Every transform is a pure function: (text, rng, probability) -> (text, count).
Purity matters here -- it makes each transform unit-testable in isolation and
lets the engine apply them in any order without hidden state. ``count`` is the
number of edits actually performed, used for the CLI's change report.
"""

from __future__ import annotations

import random
import re

from .metrics import words
from .patterns import (
    CONTRACTIONS,
    FILLERS,
    HEDGES,
    MERGE_CONNECTORS,
    OPINION_MARKERS,
    AI_PHRASE_RULES,
    match_case,
)

# Sentence boundary that keeps the terminator attached to its sentence.
_SENT_RE = re.compile(r"(?<=[.!?。！？])\s+(?=[\"'“‘(]?[A-Za-z\u4e00-\u9fff])")
_COMMA_RE = re.compile(r",(?=\s)")
_END_PUNCT = ".!?。！？"

# Inserting an interjection next to a conjunction doubles the connector and
# reads worse than the original ("..., and yeah, and it is ..."). Checking the
# neighbouring word keeps rhythm edits from creating new tells.
_CONJUNCTIONS = frozenset({"and", "but", "so", "though", "yet", "plus", "also", "because"})

# Do not stack a stance marker on top of a connector or another stance marker
# that an earlier pass (or a phrase rule) already placed at the front.
_LEAD_MARKER_RE = re.compile(
    r"^(?:My take on it|I'd argue|Personally|If you ask me|To my eye|"
    r"Here's how I see it|On top of that|What's more|Additionally|"
    r"Furthermore|Also|So|But|And|Though)\b",
    re.IGNORECASE,
)
_CLOSING_MARKER_RE = re.compile(
    r"(?:that's how I see it|my read on it|I could be wrong)", re.IGNORECASE
)

# Pre-compiled once at import; the rules themselves are plain data.
_COMPILED_RULES = tuple((rule.compiled(), rule.replacements) for rule in AI_PHRASE_RULES)
_COMPILED_CONTRACTIONS = tuple(
    (re.compile(pattern, re.IGNORECASE), replacement)
    for pattern, replacement in CONTRACTIONS
)
_PERIOD_RE = re.compile(r"(?<=[a-z]{2})\.(?=\s+[\"'“‘(]?[A-Z])")


def _should(rng: random.Random, probability: float) -> bool:
    """Bernoulli trial with a clamped probability."""
    return rng.random() < max(0.0, min(1.0, probability))


def _lower_first(text: str) -> str:
    """Lower-case only the first alphabetic character."""
    for i, ch in enumerate(text):
        if ch.isalpha():
            return text[:i] + ch.lower() + text[i + 1 :]
    return text


def _add_period(sentence: str) -> str:
    """Ensure a sentence ends in terminal punctuation."""
    return sentence if sentence and sentence[-1] in _END_PUNCT else sentence + "."


def replace_ai_phrases(
    text: str, rng: random.Random, probability: float
) -> tuple[str, int]:
    """Swap high-frequency model phrases for colloquial equivalents.

    Case of the original phrase is preserved so "Additionally" does not become
    "also" mid-sentence. Only a fraction of matches are rewritten, controlled
    by *probability*, which keeps the result from sounding like a thesaurus.
    """
    count = 0

    def substitute(match: re.Match[str], choices: tuple[str, ...]) -> str:
        nonlocal count
        if not _should(rng, probability):
            return match.group(0)
        count += 1
        return match_case(match.group(0), rng.choice(choices))

    for pattern, choices in _COMPILED_RULES:
        text = pattern.sub(lambda m, c=choices: substitute(m, c), text)
    return text, count


def contract(
    text: str, rng: random.Random, probability: float
) -> tuple[str, int]:
    """Replace formal auxiliary forms with contractions ("do not" -> "don't")."""
    count = 0

    def substitute(match: re.Match[str], replacement: str) -> str:
        nonlocal count
        if not _should(rng, probability):
            return match.group(0)
        count += 1
        return match_case(match.group(0), replacement)

    for pattern, replacement in _COMPILED_CONTRACTIONS:
        text = pattern.sub(lambda m, r=replacement: substitute(m, r), text)
    return text, count


def _split_long_sentence(sentence: str, rng: random.Random, threshold: int) -> list[str]:
    """Cut an over-long sentence at a comma into two natural sentences."""
    if len(words(sentence)) <= threshold:
        return [sentence]
    commas = [m.start() for m in _COMMA_RE.finditer(sentence)]
    if not commas:
        return [sentence]

    # Prefer a comma near the middle so neither half turns into a fragment.
    target = len(sentence) / 2
    best = min(commas, key=lambda pos: abs(pos - target))
    left, right = sentence[:best].rstrip(), sentence[best + 1 :].lstrip()
    if len(words(left)) < 5 or len(words(right)) < 5:
        return [sentence]
    return [_add_period(left), right[:1].upper() + right[1:]]


def _merge_pair(first: str, second: str, rng: random.Random) -> list[str]:
    """Join two short sentences with a conversational connector."""
    head = first.rstrip(_END_PUNCT).rstrip()
    tail = _lower_first(second)
    connector = rng.choice(MERGE_CONNECTORS)
    return [_add_period(f"{head}, {connector} {tail}")]


def _inject_filler(sentence: str, rng: random.Random) -> str:
    """Drop a short interjection after the first comma, or at the front.

    Both slots are skipped when the neighbouring word is already a
    conjunction, so rhythm edits never stack connectors on top of each other.
    """
    filler = rng.choice(FILLERS)
    comma = sentence.find(", ")
    if 0 < comma < len(sentence) - 2 and len(words(sentence[:comma])) >= 4:
        head = re.match(r"[A-Za-z']+", sentence[comma + 2 :])
        if not head or head.group(0).lower() not in _CONJUNCTIONS:
            return f"{sentence[:comma]}, {filler}{sentence[comma:]}"
    if len(words(sentence)) >= 6:
        head = re.match(r"[A-Za-z']+", sentence)
        if not head or head.group(0).lower() not in _CONJUNCTIONS:
            return f"{filler}, {_lower_first(sentence)}"
    return sentence


def shape_rhythm(
    text: str,
    rng: random.Random,
    probability: float,
    target_burstiness: float = 0.72,
) -> tuple[str, int]:
    """Break the metronome: split long sentences, merge clipped ones.

    Burstiness is the variance of sentence lengths. Models write evenly sized
    sentences, so raising the variance usually lowers detection scores more
    than any single word swap. The target parameter biases how eager we are to
    split and merge, but the process is deliberately stochastic -- a perfectly
    regular "short, short, long" pattern would itself be a tell.
    """
    sentences = [s.strip() for s in _SENT_RE.split(text) if s.strip()]
    if not sentences:
        return text, 0

    eagerness = max(0.0, min(1.0, probability * (0.6 + 0.6 * target_burstiness)))
    count = 0
    result: list[str] = []

    i = 0
    while i < len(sentences):
        current = sentences[i]
        n_words = len(words(current))

        # Long sentences get cut at a comma.
        if n_words >= 22 and _should(rng, eagerness):
            pieces = _split_long_sentence(current, rng, threshold=18)
            if len(pieces) > 1:
                result.extend(pieces)
                count += 1
                i += 1
                continue

        # Short sentences get welded to their neighbour.
        if (
            n_words <= 8
            and i + 1 < len(sentences)
            and len(words(sentences[i + 1])) <= 14
            and _should(rng, eagerness * 0.8)
        ):
            result.extend(_merge_pair(current, sentences[i + 1], rng))
            count += 1
            i += 2
            continue

        result.append(current)
        i += 1

    # Interjections land in one or two sentences, never all of them.
    for idx in range(len(result)):
        if len(words(result[idx])) >= 10 and _should(rng, eagerness * 0.28):
            result[idx] = _inject_filler(result[idx], rng)
            count += 1

    return " ".join(result), count


def inject_voice(
    text: str, rng: random.Random, probability: float, opinions: bool = True
) -> tuple[str, int]:
    """Add first-person stance markers and light hedging.

    Detectors key on impersonal, confidently uniform prose. First-person
    framing and uncertainty are strong human signals, but they change meaning
    slightly, so this transform is opt-in via ``config.opinions``.
    """
    if not opinions or not text.strip():
        return text, 0

    count = 0
    if (
        _should(rng, probability * 0.32)
        and len(words(text)) > 25
        and not _LEAD_MARKER_RE.match(text)
    ):
        marker = rng.choice(OPINION_MARKERS)
        opener = text[:1].upper() + text[1:] if marker.endswith(":") else text
        text = f"{marker} {opener}"
        count += 1

    if _should(rng, probability * 0.22):
        sentences = [s.strip() for s in _SENT_RE.split(text) if s.strip()]
        if len(sentences) >= 2 and not _CLOSING_MARKER_RE.search(sentences[-1]):
            closing = rng.choice(
                (
                    "At least that's how I see it.",
                    "That's my read on it, anyway.",
                    "I could be wrong about that bit.",
                )
            )
            sentences[-1] = sentences[-1].rstrip(_END_PUNCT) + ". " + closing
            text = " ".join(sentences)
            count += 1

    # A single hedge in a long paragraph breaks the tone without muddying it.
    if _should(rng, probability * 0.20) and len(words(text)) > 20:
        candidate = rng.choice(HEDGES)
        text = re.sub(r"\bvery\b", candidate, text, count=1)
        count += 1

    return text, count


def vary_punctuation(
    text: str, rng: random.Random, probability: float
) -> tuple[str, int]:
    """Replace an occasional full stop with a dash or ellipsis.

    Humans interrupt themselves. Uniform terminal punctuation is a subtle but
    consistent machine tell; one or two irregular stops per document is enough.
    """
    count = 0

    def substitute(match: re.Match[str]) -> str:
        nonlocal count
        if not _should(rng, probability * 0.45):
            return match.group(0)
        count += 1
        return rng.choice((" —", "...", " –"))

    text = _PERIOD_RE.sub(substitute, text)
    return text, count

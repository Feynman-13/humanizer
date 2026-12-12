"""Local, dependency-free estimates of the two signals detectors rely on.

AI detectors are not magic. Most of them reduce a document to two numbers:

* **perplexity** -- how surprising the word choices are to a language model.
  Machine prose picks highly probable words, so its perplexity is low.
* **burstiness** -- the variance of sentence lengths. Models produce evenly
  sized sentences; people produce a few clipped fragments next to long,
  rambling ones.

We cannot run a full LM here without dragging in a multi-gigabyte dependency,
so this module computes *proxy* scores from surface statistics. They are
calibrated to rank "machine-like" vs "human-like" text, not to impersonate any
specific commercial detector. The CLI labels them as estimates for that reason.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import asdict, dataclass

from .patterns import AI_PHRASE_RULES

_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+(?:\.\d+)?")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+|\n+")

# Roughly the top 120 English function/content words. A high share of these is
# the classic signature of model-generated prose: safe, generic, predictable.
COMMON_WORDS = frozenset(
    """the be to of and a in that have i it for not on with he as you do at
    this but his by from they we say her she or an will my one all would there
    their what so up out if about who get which go me when make can like time
    no just him know take people into year your good some could them see other
    than then now look only come its over think also back after use two how our
    work first well way even new want because any these give day most us""".split()
)

# Template phrases compiled once. A high density of these is the strongest
# single "written by a model" tell, stronger than vocabulary statistics alone.
_MARKER_PATTERNS = tuple(rule.compiled() for rule in AI_PHRASE_RULES)


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """Clamp *value* into [low, high]."""
    return max(low, min(high, value))


def words(text: str) -> list[str]:
    """Lower-cased word tokens, including numbers as single tokens."""
    return [m.group(0).lower() for m in _WORD_RE.finditer(text)]


def split_sentences(text: str) -> list[str]:
    """Split on sentence-ending punctuation or blank lines, keeping order."""
    return [part.strip() for part in _SENTENCE_SPLIT_RE.split(text) if part.strip()]


def sentence_lengths(text: str) -> list[int]:
    """Word count of every non-empty sentence."""
    return [len(words(s)) for s in split_sentences(text) if words(s)]


def perplexity_proxy(text: str) -> float:
    """Estimate lexical surprise in [0, 1]. Higher reads as more human.

    Four cheap signals are blended:

    1. share of very common words (models over-select these),
    2. coefficient of variation of word lengths (models are too uniform),
    3. share of longer, uncommon words (people reach for specific nouns),
    4. density of stock template phrases ("additionally", "in conclusion").

    The fourth term matters: generated prose can be lexically rich and still
    give itself away through its scaffolding.
    """
    toks = words(text)
    if len(toks) < 3:
        return 0.5  # not enough evidence either way

    n = len(toks)
    common_ratio = sum(w in COMMON_WORDS for w in toks) / n
    lengths = [len(w) for w in toks]
    mean_len = statistics.fmean(lengths)
    len_cv = statistics.pstdev(lengths) / mean_len if mean_len else 0.0
    rare_ratio = sum(len(w) > 7 and w not in COMMON_WORDS for w in toks) / n

    lexical = clamp((0.62 - common_ratio) / 0.25)
    variety = clamp(len_cv / 0.55)
    rarity = clamp(rare_ratio / 0.28)

    markers = sum(len(pattern.findall(text)) for pattern in _MARKER_PATTERNS)
    # One stock phrase per ~18 words is effectively the ceiling.
    marker_density = markers / max(1.0, n / 18.0)
    template_penalty = 1.0 - clamp(marker_density)

    return clamp(
        0.35 * lexical
        + 0.20 * variety
        + 0.20 * rarity
        + 0.25 * template_penalty
    )


def burstiness(text: str) -> float:
    """Estimate sentence-rhythm variance in [0, 1]. Higher is more human.

    The coefficient of variation of sentence lengths is the standard proxy.
    Human prose usually lands near 0.5-0.9; generated prose clusters near 0.3.
    """
    lengths = [n for n in sentence_lengths(text) if n > 0]
    if len(lengths) < 2:
        return 0.32
    mean_len = statistics.fmean(lengths)
    if mean_len == 0:
        return 0.32
    cv = statistics.pstdev(lengths) / mean_len
    return clamp(cv / 0.75)


@dataclass(frozen=True)
class TextMetrics:
    """Snapshot of the detector-facing statistics of one document."""

    perplexity_proxy: float
    burstiness: float
    risk: float
    sentence_count: int
    avg_sentence_len: float
    word_count: int

    def as_dict(self) -> dict[str, float | int]:
        return asdict(self)


def risk_from(perplexity: float, burst: float) -> float:
    """Combine both signals into a 0-100 'looks generated' estimate."""
    return round(100.0 * (0.58 * (1.0 - perplexity) + 0.42 * (1.0 - burst)), 1)


def measure(text: str) -> TextMetrics:
    """Measure a document in one pass."""
    lengths = sentence_lengths(text)
    ppl = perplexity_proxy(text)
    burst = burstiness(text)
    return TextMetrics(
        perplexity_proxy=round(ppl, 3),
        burstiness=round(burst, 3),
        risk=risk_from(ppl, burst),
        sentence_count=len(lengths),
        avg_sentence_len=round(statistics.fmean(lengths), 2) if lengths else 0.0,
        word_count=len(words(text)),
    )


def verdict(risk: float) -> str:
    """Human-readable band for a risk score."""
    if risk >= 62:
        return "high"
    if risk >= 40:
        return "medium"
    return "low"

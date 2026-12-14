"""The rewrite engine: orchestration, span protection and scoring."""

from __future__ import annotations

import random
import re
import secrets
import time
from collections import Counter
from dataclasses import dataclass, replace

from .config import HumanizeConfig
from .metrics import TextMetrics, measure
from .patterns import PROTECTED_RE
from .transforms import (
    contract,
    inject_voice,
    replace_ai_phrases,
    shape_rhythm,
    vary_punctuation,
)

# A span placeholder is deliberately made of characters no word regex will
# match, so protected code/links cannot be rewritten mid-transform.
_PLACEHOLDER_FMT = "\x00\x01H{}\x00"

# Sentence punctuation a bare URL may end with. Peel it off before hiding so
# cleanup and punctuation variation still see it; restoration puts it back.
_URL_TRAILING_PUNCT = ".,;:!?)]}"


@dataclass(frozen=True)
class HumanizeResult:
    """Rewritten text plus before/after detector-facing measurements."""

    text: str
    original: TextMetrics
    rewritten: TextMetrics
    applied: dict[str, int]
    elapsed_ms: float

    @property
    def risk_drop(self) -> float:
        """Points of estimated detection risk removed by the rewrite."""
        return round(self.original.risk - self.rewritten.risk, 1)


def _protect(text: str, config: HumanizeConfig) -> tuple[str, dict[str, str]]:
    """Hide code spans, links, HTML and custom patterns before rewriting.

    Rewriting a URL or a code identifier would break the document; hiding them
    behind opaque tokens keeps the rest of the paragraph free to change while
    those spans survive byte-for-byte.
    """
    store: dict[str, str] = {}
    counter = 0

    def hide(match: re.Match[str]) -> str:
        nonlocal counter
        key = _PLACEHOLDER_FMT.format(counter)
        counter += 1
        matched = match.group(0)
        # A bare URL's regex swallows the sentence punctuation that follows it.
        # Leave that punctuation outside the placeholder so cleanup and
        # punctuation transforms still see it, then restore it verbatim.
        if matched.startswith(("http://", "https://")):
            trailing = ""
            while matched and matched[-1] in _URL_TRAILING_PUNCT:
                trailing = matched[-1] + trailing
                matched = matched[:-1]
            store[key] = matched
            return key + trailing
        store[key] = match.group(0)
        return key

    text = PROTECTED_RE.sub(hide, text)
    for source in config.protected_patterns:
        text = re.compile(source).sub(hide, text)
    return text, store


def _restore(text: str, store: dict[str, str]) -> str:
    """Put protected spans back in place, innermost token first.

    A later custom pattern can match the digits inside an earlier placeholder,
    nesting one token inside another. Restoring in creation order would strand
    the inner token; reverse order peels them apart correctly.
    """
    for token, original in reversed(list(store.items())):
        text = text.replace(token, original)
    return text


def _clean(text: str) -> str:
    """Normalise whitespace introduced by sentence surgery."""
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r" +\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Template replacements that already end in a comma (e.g. "long story
    # short,") can collide with the comma that followed the original phrase.
    text = re.sub(r",\s*,", ",", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return text.strip()


def humanize(text: str, config: HumanizeConfig | None = None) -> HumanizeResult:
    """Rewrite *text*, keeping the best of several independent attempts.

    A single stochastic pass can land on a worse rhythm than the input. Run
    ``config.candidates`` passes with derived seeds and keep the one with the
    lowest estimated risk. With a fixed seed the whole selection is
    deterministic, so a (text, seed) pair always yields the same output.
    """
    cfg = config or HumanizeConfig()
    if cfg.candidates <= 1:
        return _humanize_once(text, cfg)

    base_seed = cfg.seed if cfg.seed is not None else secrets.randbits(31)
    best: HumanizeResult | None = None
    total_ms = 0.0
    for index in range(cfg.candidates):
        trial = replace(cfg, seed=base_seed + index * 7919, candidates=1)
        candidate = _humanize_once(text, trial)
        total_ms += candidate.elapsed_ms
        if best is None or candidate.rewritten.risk < best.rewritten.risk:
            best = candidate

    assert best is not None  # candidates >= 1 by config invariant
    return replace(best, elapsed_ms=round(total_ms, 2))


def _humanize_once(text: str, cfg: HumanizeConfig) -> HumanizeResult:
    """Run one transform chain with one RNG stream.

    The transform order matters: lexical substitutions run first so later
    rhythm work sees the final word counts. Every transform is scaled by
    ``config.intensity``.
    """
    rng = random.Random(cfg.seed)
    started = time.perf_counter()

    original = measure(text)
    hidden, store = _protect(text, cfg)

    applied: Counter[str] = Counter()
    pieces: list[str] = []
    # Split on blank lines but keep them, so paragraph structure is preserved.
    for part in re.split(r"(\n\s*\n)", hidden):
        if not part.strip():
            pieces.append(part)
            continue

        current = part
        current, n = replace_ai_phrases(current, rng, cfg.intensity * 0.95)
        applied["lexical"] += n

        if cfg.colloquial:
            current, n = contract(current, rng, cfg.intensity * 0.75)
            applied["contractions"] += n

        if cfg.rhythm:
            current, n = shape_rhythm(
                current,
                rng,
                cfg.intensity * 0.90,
                cfg.target_burstiness,
            )
            applied["rhythm"] += n

        current, n = inject_voice(current, rng, cfg.intensity, cfg.opinions)
        applied["voice"] += n

        if cfg.punctuation:
            current, n = vary_punctuation(current, rng, cfg.intensity)
            applied["punctuation"] += n

        pieces.append(current)

    result = _restore(_clean("".join(pieces)), store)
    rewritten = measure(result)
    elapsed = (time.perf_counter() - started) * 1000.0

    return HumanizeResult(
        text=result,
        original=original,
        rewritten=rewritten,
        applied=dict(applied),
        elapsed_ms=round(elapsed, 2),
    )

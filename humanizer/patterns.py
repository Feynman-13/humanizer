"""Rewrite vocabulary: AI tells, human alternatives, and protected spans.

The tables here are the engine's "dictionary". Keeping them data (rather than
hard-coded conditionals) means the rewrite behaviour can be tuned without
touching control flow, and tests can assert against a single source of truth.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PhraseRule:
    """A regex matching a machine-ish phrase and the human forms to swap in."""

    pattern: str
    replacements: tuple[str, ...]
    weight: float = 1.0

    def compiled(self) -> re.Pattern[str]:
        return re.compile(self.pattern, re.IGNORECASE)


# ---------------------------------------------------------------------------
# Phrases that give generated text away. Each maps to several colloquial
# renderings so repeated passes do not converge on a single substitute.
# ---------------------------------------------------------------------------
AI_PHRASE_RULES: tuple[PhraseRule, ...] = (
    PhraseRule(
        r"\badditionally\b",
        ("also", "on top of that", "what's more", "plus"),
    ),
    PhraseRule(
        r"\bfurthermore\b",
        ("and on top of that", "what's more", "and then some"),
    ),
    PhraseRule(
        r"\bmoreover\b",
        ("and really", "and honestly", "on top of that"),
    ),
    PhraseRule(
        r"\bhowever\b",
        ("but", "though", "still", "except that"),
    ),
    PhraseRule(
        r"\btherefore\b",
        ("so", "which is why", "that's how"),
    ),
    PhraseRule(
        r"\bthus\b",
        ("so", "and that's how", "which is why"),
    ),
    PhraseRule(
        r"\bconsequently\b",
        ("so then", "which means", "and that's why"),
    ),
    PhraseRule(
        r"\bnevertheless\b",
        ("even so", "and yet", "all the same"),
    ),
    PhraseRule(
        r"\bnonetheless\b",
        ("still", "even so", "all the same"),
    ),
    PhraseRule(
        r"\bin conclusion\b",
        ("so, bottom line", "anyway", "to wrap this up", "long story short,"),
    ),
    PhraseRule(
        r"\bin summary\b",
        ("so, to sum up", "the gist of it", "long story short,"),
    ),
    PhraseRule(
        r"\boverall\b",
        ("all in all", "at the end of the day", "by and large"),
    ),
    PhraseRule(
        r"\bit is important to note that\b",
        ("it's worth noting that", "here's the thing —", "keep in mind that"),
    ),
    PhraseRule(
        r"\bit is worth noting that\b",
        ("it's worth noting that", "and here's a detail that matters:", "note that"),
    ),
    PhraseRule(
        r"\bit should be noted that\b",
        ("it should be said that", "note that", "bear in mind that"),
    ),
    PhraseRule(
        r"\bneedless to say\b",
        ("obviously", "no surprise here,", "naturally"),
    ),
    PhraseRule(
        r"\bdelve into\b",
        ("dig into", "get into", "pick apart", "take a closer look at"),
    ),
    PhraseRule(
        r"\butilize\b",
        ("use", "lean on", "work with", "make do with"),
    ),
    PhraseRule(
        r"\butilize[sd]\b",
        ("used", "leaned on", "worked with"),
    ),
    PhraseRule(
        r"\bfacilitate\b",
        ("help", "ease", "speed up"),
    ),
    PhraseRule(
        r"\bleverage\b",
        ("use", "lean on", "get the most out of", "make the most of"),
    ),
    PhraseRule(
        r"\bfoster\b",
        ("help", "build up", "give room to"),
    ),
    PhraseRule(
        r"\bmyriad of\b",
        ("a bunch of", "loads of", "all kinds of"),
    ),
    PhraseRule(
        r"\ba wide range of\b",
        ("all sorts of", "a whole pile of", "every kind of"),
    ),
    PhraseRule(
        r"\bcrucial\b",
        ("key", "central", "pivotal"),
    ),
    PhraseRule(
        r"\bessential\b",
        ("key", "vital", "indispensable"),
    ),
    PhraseRule(
        r"\bsignificant\b",
        ("big", "real", "hard to miss"),
    ),
    PhraseRule(
        r"\bsubstantial\b",
        ("sizeable", "considerable", "pretty hefty"),
    ),
    PhraseRule(
        r"\brobust\b",
        ("solid", "reliable", "well-built"),
    ),
    PhraseRule(
        r"\bseamless\b",
        ("smooth", "clean", "seamless-feeling"),
    ),
    PhraseRule(
        r"\bcomprehensive\b",
        ("full", "wide-ranging", "thorough"),
    ),
    PhraseRule(
        r"\bin today's fast-paced world\b",
        ("these days", "right now", "these days, with everything moving fast,"),
    ),
    PhraseRule(
        r"\bin the ever-evolving\b",
        ("in the shifting", "in the changing", "in the messy, moving"),
    ),
    PhraseRule(
        r"\bgame[ -]changer\b",
        ("game changer", "real game changer", "big deal"),
    ),
    PhraseRule(
        r"\btestament to\b",
        ("proof of", "a sign of", "a mark of"),
    ),
    PhraseRule(
        r"\bnavigate the complexities of\b",
        ("figure out", "make sense of", "work your way through"),
    ),
    PhraseRule(
        r"\bplay a (?:crucial|vital|key) role in\b",
        ("matter a lot in", "do a lot of the work in", "drive much of"),
    ),
    PhraseRule(
        r"\bit is clear that\b",
        ("it's clear that", "you can see that", "it's pretty obvious that"),
    ),
    PhraseRule(
        r"\bthere is no doubt that\b",
        ("no question,", "plain and simple,", "one thing's for sure:"),
    ),
    PhraseRule(
        r"\bwhen it comes to\b",
        ("for", "when you're dealing with", "when we're talking about"),
    ),
    PhraseRule(
        r"\bwith the advent of\b",
        ("with the rise of", "since the arrival of", "after the coming of"),
    ),
    PhraseRule(
        r"\bin order to\b",
        ("to", "so you can", "just to"),
    ),
    PhraseRule(
        r"\bhas the potential to\b",
        ("could", "might just", "is well placed to"),
    ),
    PhraseRule(
        r"\bthe reality is that\b",
        ("the truth is,", "fact is,", "here's the reality:"),
    ),
    PhraseRule(
        r"\bat the end of the day\b",
        ("in the end", "when it's all said and done", "ultimately"),
    ),
)

# Formal -> contracted forms. Applied conservatively: a formal register is
# sometimes intentional, so the caller scales the probability by intensity.
CONTRACTIONS: tuple[tuple[str, str], ...] = (
    (r"\bdo not\b", "don't"),
    (r"\bdoes not\b", "doesn't"),
    (r"\bdid not\b", "didn't"),
    (r"\bis not\b", "isn't"),
    (r"\bare not\b", "aren't"),
    (r"\bwas not\b", "wasn't"),
    (r"\bwere not\b", "weren't"),
    (r"\bwill not\b", "won't"),
    (r"\bwould not\b", "wouldn't"),
    (r"\bcould not\b", "couldn't"),
    (r"\bshould not\b", "shouldn't"),
    (r"\bcannot\b", "can't"),
    (r"\bit is\b", "it's"),
    (r"\bthat is\b", "that's"),
    (r"\bthere is\b", "there's"),
    (r"\bthere are\b", "there're"),
    (r"\bwhat is\b", "what's"),
    (r"\bwho is\b", "who's"),
    (r"\bI am\b", "I'm"),
    (r"\bwe are\b", "we're"),
    (r"\byou are\b", "you're"),
    (r"\bthey are\b", "they're"),
    (r"\bhe is\b", "he's"),
    (r"\bshe is\b", "she's"),
    (r"\blet us\b", "let's"),
    (r"\bhave not\b", "haven't"),
    (r"\bhas not\b", "hasn't"),
    (r"\bhad not\b", "hadn't"),
)

# Short conversational interjections. Dropped into a sentence to break the
# metronome of uniformly polished clauses.
FILLERS: tuple[str, ...] = (
    "honestly",
    "to be fair",
    "I mean",
    "look",
    "you know",
    "frankly",
    "if I'm being honest",
    "more or less",
)

# First-person stance markers. These raise perceived authorship.
OPINION_MARKERS: tuple[str, ...] = (
    "My take on it:",
    "I'd argue",
    "Personally,",
    "If you ask me,",
    "To my eye,",
    "Here's how I see it:",
)

# Connectors used when two short sentences are merged into one longer,
# more irregular one.
MERGE_CONNECTORS: tuple[str, ...] = (
    "and then",
    "but then",
    "so",
    "plus",
    "though",
    "and yeah",
    "which is why",
)

# Hedges make prose less certain and therefore less model-like.
HEDGES: tuple[str, ...] = (
    "pretty much",
    "kind of",
    "sort of",
    "more or less",
    "roughly",
    "fairly",
)

# Spans that must survive rewriting byte-for-byte: fenced code, inline code,
# links, HTML tags and bare URLs.
PROTECTED_RE = re.compile(
    r"```.*?```"          # fenced code blocks
    r"|`[^`\n]+`"          # inline code
    r"|\[[^\]\n]*\]\([^)\n]*\)"  # markdown links
    r"|<[^>\n]+>"          # html tags
    r"|https?://\S+",      # bare URLs
    re.DOTALL,
)


def match_case(source: str, target: str) -> str:
    """Copy the capitalisation of *source* onto *target*."""
    if source.isupper():
        return target.upper()
    if source[:1].isupper():
        return target[:1].upper() + target[1:]
    return target

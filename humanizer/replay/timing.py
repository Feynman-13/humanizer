"""Human keyboard timing model.

Numbers are milliseconds. The distributions are deliberately skewed: fast
bursts inside a word, long rare stalls at thought boundaries. Everything is
driven by a caller-supplied ``random.Random`` so a script is reproducible from
its seed.
"""

from __future__ import annotations

import math
import random
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import Boundary

# Bigrams the fingers know well; typing them is measurably quicker.
COMMON_BIGRAMS = frozenset(
    "th he in er an re on at en nd ti es or te of ed is it al ar st to nt ng se ha as ou io le ve co me de hi ri ro ic ne ea ra ce li ch ll be ma si om ur".split()
)

PUNCT = set(".,;:!?\"'()[]{}—-")

BOUNDARY_PAUSE: dict[str, tuple[int, int]] = {
    "continuation": (120, 420),
    "clause": (280, 820),
    "sentence": (720, 2200),
    "paragraph": (2000, 6200),
}


def base_delay(ch: str, prev: str) -> float:
    """Base inter-keystroke interval for one character."""
    if ch == "\n":
        return 380.0
    if ch == "\t":
        return 150.0
    if ch == " ":
        return 140.0 if prev and (prev.isalnum() or prev in ".,;:!?") else 70.0
    if ch.isupper():
        return 135.0
    if ch.isdigit():
        return 120.0
    if ch in PUNCT:
        return 175.0
    return 95.0


def stroke_delays(text: str, rng: random.Random, speed: float = 1.0) -> list[int]:
    """Return per-character delays for *text* with log-normal jitter."""
    delays: list[int] = []
    prev = ""
    for ch in text:
        base = base_delay(ch, prev)
        if prev and (prev + ch).lower() in COMMON_BIGRAMS:
            base *= 0.78
        jitter = math.exp(rng.gauss(-0.05, 0.30))
        delays.append(int(max(35, min(700, base * jitter / max(0.1, speed)))))
        prev = ch
    return delays


def backspace_delays(count: int, rng: random.Random, speed: float = 1.0) -> list[int]:
    """Delays for a run of backspaces; slightly faster than normal keys."""
    return [
        int(max(30, min(180, rng.gauss(78, 18) / max(0.1, speed))))
        for _ in range(count)
    ]


def pause_delay(
    boundary: Boundary, hesitation: float, rng: random.Random, speed: float = 1.0
) -> int:
    """Draw a thinking pause, skewed toward the short end of the range."""
    lo, hi = BOUNDARY_PAUSE[boundary]
    u = rng.random() ** 1.7  # bias short; long stalls stay rare
    base = lo * (hi / lo) ** u
    base *= 0.65 + max(0.0, min(1.0, hesitation)) * 1.5
    return int(max(60, base / max(0.1, speed)))


def activity_pause(kind: str, rng: random.Random, speed: float = 1.0) -> int:
    """Dwell time for a non-typing beat, in milliseconds.

    A glance away from the screen lasts longer than a small mouse correction;
    both stay short enough that the OBS footage still reads as continuous work.
    """
    low, high = (900, 2600) if kind == "glance" else (350, 1100)
    return int(max(120, rng.uniform(low, high) / max(0.1, speed)))


def mouse_drift(rng: random.Random) -> tuple[int, int]:
    """A small relative cursor move, returned as (dx, dy) in pixels."""
    angle = rng.random() * 2 * math.pi
    distance = rng.randint(12, 45)
    return round(math.cos(angle) * distance), round(math.sin(angle) * distance)


_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")


def revision_point(span: str, rng: random.Random) -> tuple[int, int, str] | None:
    """Pick a word and return (start, end, typo) for a believable correction.

    Two typo styles: dropping one letter, or doubling one. Both are fixed with
    exactly ``len(typo)`` backspaces, so the compiled script always reproduces
    the original span after the correction.
    """
    candidates = [m for m in _WORD_RE.finditer(span) if len(m.group()) >= 4]
    if not candidates:
        return None
    m = rng.choice(candidates)
    word = m.group()
    if len(word) >= 6 and rng.random() < 0.5:
        i = rng.randrange(1, len(word) - 1)
        typo = word[:i] + word[i] + word[i:]
    else:
        i = rng.randrange(1, len(word))
        typo = word[:i] + word[i + 1 :]
    return m.start(), m.end(), typo

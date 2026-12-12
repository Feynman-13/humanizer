"""Turn a finished document into a simulated human thinking process.

Two backends produce the same ``ThinkingPlan``:

* the local heuristic (default) splits on paragraphs, sentences and clauses and
  assigns cognitive labels from the text's own cues; it needs no network;
* the LLM backend asks an OpenAI-compatible model for a JSON thought stream.
  If the model's spans do not reconstruct the input exactly, or no key is
  configured, the planner falls back to the heuristic.

Both keep the writer's "inner voice" in ``Thought.intent`` so the reasoning
behind each pause is inspectable, not hidden inside a random delay.
"""

from __future__ import annotations

import json
import os
import random
import re
import urllib.error
import urllib.request
from typing import TYPE_CHECKING

from .models import Boundary, ThinkingPlan, Thought

if TYPE_CHECKING:
    pass

_PARA_RE = re.compile(r"\n[ \t]*\n+")
# CJK punctuation does not need a following space, so allow a zero-width break
# after it. The separator (when there is one) stays with the following span.
_SENT_RE = re.compile(r"(?<=[.!?。！？])[ \t]+|(?<=[。！？])")
_CLAUSE_RE = re.compile(r"(?<=[,;:，；：])[ \t]+|(?<=[，；：])|\s+—\s+")

_HEDGES = ("maybe", "perhaps", "might", "seem", "arguably", "likely", "roughly")
_OPENERS = (
    "decide what this paragraph is really about",
    "line up the next point before I commit",
    "work out how to open without over-explaining",
    "set up the claim, then back it up",
)
_MIDDLES = (
    "find the right word for this clause",
    "keep the example concrete",
    "re-read the last line and continue",
    "add the qualification here",
    "hold the thread across the comma",
)
_CLOSERS = (
    "land the sentence and move on",
    "close the thought before the next one",
    "check it reads like something I would say",
)

LLM_SYSTEM_PROMPT = """You model how one person writes a finished document in a word processor, one thought at a time.

Given the text, return a JSON array describing the writing process. Each element has:
  "span": a verbatim substring of the input,
  "intent": a short first-person note (max 12 words) on what the writer is thinking right then,
  "boundary": one of "paragraph", "sentence", "clause", "continuation" — the kind of break that precedes this span,
  "hesitation": a number from 0.0 to 1.0 for how long the writer stalls here,
  "revise": true if the writer would naturally backspace and reword something here.

Hard rules:
- Concatenating every span in order must reproduce the input EXACTLY, character for character.
- Break at natural thinking points: paragraph starts, sentence ends, and clauses after commas.
- Mark the first span of every paragraph as "paragraph"; the first span after a full stop as "sentence"; after a comma or dash as "clause".
- Raise hesitation before a new point, an exact number, a name, or a carefully worded claim.
- Set revise on roughly one span in eight, only where a small correction is plausible.
- Return ONLY the JSON array. No markdown fence, no commentary."""


def _split_keep(text: str, pattern: re.Pattern[str]) -> list[str]:
    """Split at each match but keep the separator with the following piece."""
    pieces: list[str] = []
    pos = 0
    for match in pattern.finditer(text):
        pieces.append(text[pos : match.start()])
        pos = match.start()
    pieces.append(text[pos:])
    return [p for p in pieces if p]


def _intent(pi: int, si: int, ci: int, clause: str, rng: random.Random) -> str:
    low = clause.lower()
    if "?" in clause or "？" in clause:
        return "work out the question I actually want to ask"
    if any(h in low for h in _HEDGES):
        return "soften the claim so it sounds considered"
    if re.search(r"\d|https?://|www\.", clause):
        return "double-check the exact figure before typing it"
    if ci == 0 and si == 0:
        return rng.choice(_OPENERS)
    if si > 0 and ci == 0 and len(clause.strip()) < 60:
        return rng.choice(_CLOSERS)
    return rng.choice(_MIDDLES)


def _hesitation(clause: str, boundary: Boundary, rng: random.Random) -> float:
    words = clause.split()
    value = 0.12 + min(0.22, len(words) * 0.012)
    low = clause.lower()
    if any(h in low for h in _HEDGES) or re.search(r"\d|https?://", clause):
        value += 0.18
    if boundary in ("sentence", "paragraph"):
        value += 0.14
    value += rng.uniform(-0.05, 0.05)
    return round(max(0.03, min(0.92, value)), 3)


def heuristic_plan(text: str, seed: int | None = None) -> ThinkingPlan:
    """Local thinking-plan builder. Works offline, deterministic with a seed."""
    rng = random.Random(seed)
    thoughts: list[Thought] = []
    for pi, para in enumerate(_split_keep(text, _PARA_RE)):
        for si, sent in enumerate(_split_keep(para, _SENT_RE)):
            clauses = _split_keep(sent, _CLAUSE_RE)
            for ci, clause in enumerate(clauses):
                boundary: Boundary = "continuation"
                if ci == 0:
                    boundary = "paragraph" if si == 0 else "sentence"
                else:
                    previous = clauses[ci - 1].rstrip()
                    # A comma stays with the span before it; an em dash is
                    # swallowed by the separator and reappears here.
                    if previous.endswith((",", ";", ":", "，", "；", "：")) or clause.lstrip().startswith("—"):
                        boundary = "clause"
                words = len(clause.split())
                revise = words >= 3 and rng.random() < 0.12
                thoughts.append(
                    Thought(
                        span=clause,
                        intent=_intent(pi, si, ci, clause, rng),
                        boundary=boundary,
                        hesitation=_hesitation(clause, boundary, rng),
                        revise=revise,
                    )
                )
    return ThinkingPlan(tuple(thoughts), source="heuristic")


def _call_chat(
    prompt: str,
    *,
    api_key: str | None,
    base_url: str | None,
    model: str | None,
    timeout: float,
) -> str:
    key = api_key or os.environ.get("HUMANIZER_API_KEY")
    if not key:
        raise RuntimeError("HUMANIZER_API_KEY is not set; cannot run --llm planning.")
    base = (
        base_url
        or os.environ.get("HUMANIZER_BASE_URL")
        or "https://api.openai.com/v1"
    ).rstrip("/")
    name = model or os.environ.get("HUMANIZER_MODEL") or "gpt-4o-mini"
    payload = json.dumps(
        {
            "model": name,
            "temperature": 0.7,
            "messages": [
                {"role": "system", "content": LLM_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{base}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"]


def llm_plan(
    text: str,
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    timeout: float | None = None,
) -> ThinkingPlan:
    """Ask a model for a thought stream and validate it against the source."""
    raw = _call_chat(
        text,
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout=float(timeout or os.environ.get("HUMANIZER_TIMEOUT") or "45"),
    )
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("LLM plan is not a JSON array")
    thoughts: list[Thought] = []
    for item in data:
        span = item["span"]
        boundary = item.get("boundary", "continuation")
        if boundary not in ("paragraph", "sentence", "clause", "continuation"):
            boundary = "continuation"
        thoughts.append(
            Thought(
                span=span,
                intent=str(item.get("intent", "write the next line"))[:160],
                boundary=boundary,
                hesitation=max(0.0, min(1.0, float(item.get("hesitation", 0.3)))),
                revise=bool(item.get("revise", False)),
            )
        )
    if "".join(t.span for t in thoughts) != text:
        raise ValueError("LLM plan spans do not reconstruct the input")
    if not thoughts:
        raise ValueError("LLM plan is empty")
    return ThinkingPlan(
        tuple(thoughts), source="llm", model=model or os.environ.get("HUMANIZER_MODEL")
    )


def plan_thinking(
    text: str,
    *,
    use_llm: bool = False,
    seed: int | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> ThinkingPlan:
    """Build the thinking plan; use the LLM when asked and possible."""
    if use_llm:
        try:
            return llm_plan(
                text, api_key=api_key, base_url=base_url, model=model
            )
        except (RuntimeError, ValueError, KeyError, TypeError, json.JSONDecodeError, urllib.error.URLError, OSError):
            pass
    return heuristic_plan(text, seed)

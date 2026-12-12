"""Optional LLM-backed deep rewrite through any OpenAI-compatible endpoint.

The local engine handles most cases without a network call. This layer is for
documents where lexical substitution is not enough and a model needs to
restructure whole paragraphs. It uses only the standard library, so enabling it
adds no dependency -- just an API key.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .config import HumanizeConfig

SYSTEM_PROMPT = """You are a human editor rewriting text so it reads as though a specific person wrote it, not a language model.

Non-negotiable rules:
- Preserve every factual claim, number, date, name, URL and technical term. Never invent a fact.
- Keep the same language and the same paragraph count as the input.
- Vary sentence length sharply: mix short fragments of 3-6 words with long, winding sentences of 25+ words.
- Prefer concrete nouns and strong verbs. Cut abstract filler and stock transitions.
- Never use these phrases: additionally, furthermore, moreover, it is important to note, in conclusion, delve, leverage, robust, seamless, testament to, in today's fast-paced world, navigate the complexities.
- Use contractions. Allow a first-person aside or a hedge when the register permits it.
- Do not add an introduction, a conclusion, a title, or any commentary about your edits.
- Return ONLY the rewritten text."""


def llm_rewrite(
    text: str,
    config: HumanizeConfig | None = None,
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    timeout: float | None = None,
) -> str:
    """Rewrite *text* with a remote model and return the rewritten string.

    Credentials resolve in this order: explicit argument, then environment
    variable. Raises ``RuntimeError`` when no key is configured and
    ``RuntimeError`` with the HTTP status when the endpoint rejects the call.
    """
    cfg = config or HumanizeConfig()
    key = api_key or os.environ.get("HUMANIZER_API_KEY")
    if not key:
        raise RuntimeError(
            "HUMANIZER_API_KEY is not set. Export it or pass api_key= to use --llm."
        )

    base = (
        base_url
        or os.environ.get("HUMANIZER_BASE_URL")
        or "https://api.openai.com/v1"
    ).rstrip("/")
    model_name = model or os.environ.get("HUMANIZER_MODEL") or "gpt-4o-mini"
    timeout_s = float(
        timeout or os.environ.get("HUMANIZER_TIMEOUT") or "45"
    )

    system = SYSTEM_PROMPT
    if cfg.intensity < 0.5:
        system += (
            "\n\nAdditional constraint: make only light, conservative edits; "
            "keep most of the original wording."
        )
    elif cfg.intensity > 0.85:
        system += (
            "\n\nAdditional constraint: rewrite aggressively; restructure "
            "sentences and change most of the wording."
        )
    if not cfg.opinions:
        system += "\n\nDo not add first-person opinions."

    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": text},
        ],
        "temperature": 0.95,
        "top_p": 0.95,
    }
    request = urllib.request.Request(
        f"{base}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"LLM endpoint returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LLM endpoint unreachable: {exc.reason}") from exc

    try:
        return body["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:  # pragma: no cover - malformed API
        raise RuntimeError(f"Unexpected LLM response shape: {str(body)[:300]}") from exc

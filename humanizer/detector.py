"""Local estimates of how common detectors would score a document.

These are deliberately *simulations*, not calls to third-party services. They
apply different weightings to the same two signals (perplexity and burstiness)
plus a small per-service bias, so the CLI can show a directional before/after
comparison without sending the text anywhere. Treat the numbers as relative,
never as a guarantee of what a live detector will return.
"""

from __future__ import annotations

from dataclasses import dataclass

from .metrics import clamp, measure, verdict


@dataclass(frozen=True)
class DetectorEstimate:
    """One detector's simulated generated-probability."""

    name: str
    probability: float
    verdict: str


# name, weight on lexical surprise, weight on rhythm, calibration offset
_PROFILES: tuple[tuple[str, float, float, float], ...] = (
    ("GPTZero-style", 0.62, 0.38, 4.0),
    ("Winston-style", 0.50, 0.50, -2.0),
    ("Turnitin-style", 0.55, 0.45, 8.0),
)


def simulate_detectors(text: str) -> list[DetectorEstimate]:
    """Return a simulated generated-probability for each detector profile."""
    metrics = measure(text)
    results: list[DetectorEstimate] = []
    for name, lexical_weight, rhythm_weight, bias in _PROFILES:
        score = 100.0 * (
            lexical_weight * (1.0 - metrics.perplexity_proxy)
            + rhythm_weight * (1.0 - metrics.burstiness)
        )
        probability = round(clamp(score + bias, 0.0, 100.0), 1)
        results.append(DetectorEstimate(name, probability, verdict(probability)))
    return results


def format_estimates(estimates: list[DetectorEstimate]) -> str:
    """Pretty-print estimates for CLI output."""
    return "\n".join(
        f"  {item.name:<16} {item.probability:>5.1f}%  [{item.verdict}]"
        for item in estimates
    )

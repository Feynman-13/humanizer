"""ai-humanizer: detection-aware rewriting of machine-sounding prose.

Public API::

    from humanizer import humanize, HumanizeConfig, measure

    result = humanize(text, HumanizeConfig(intensity=0.8, seed=7))
    print(result.text, result.original.risk, result.rewritten.risk)
"""

from .config import HumanizeConfig
from .detector import DetectorEstimate, format_estimates, simulate_detectors
from .engine import HumanizeResult, humanize
from .metrics import TextMetrics, measure, verdict

__version__ = "0.2.0"

__all__ = [
    "DetectorEstimate",
    "HumanizeConfig",
    "HumanizeResult",
    "TextMetrics",
    "format_estimates",
    "humanize",
    "measure",
    "simulate_detectors",
    "verdict",
    "__version__",
]

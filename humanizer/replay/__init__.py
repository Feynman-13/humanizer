"""Writing-replay forger: simulate a human composing text in Word.

Public API::

    from humanizer.replay import plan_thinking, compile_script, execute

    plan = plan_thinking(open("essay.txt", encoding="utf-8").read())
    replay = compile_script(text, plan, seed=7)
    execute(replay, dry_run=True)  # preview; drop dry_run to type for real
"""

from .cli import main
from .driver import execute, format_timeline
from .models import Action, ReplayScript, Stroke, ThinkingPlan, Thought
from .obsctl import ObsController
from .planner import heuristic_plan, llm_plan, plan_thinking
from .script import (
    compile_script, load_script, respeed_script, save_script, simulate_typing,
    with_record_controls,
)

__all__ = [
    "Action",
    "ObsController",
    "ReplayScript",
    "Stroke",
    "ThinkingPlan",
    "Thought",
    "compile_script",
    "execute",
    "format_timeline",
    "heuristic_plan",
    "llm_plan",
    "load_script",
    "main",
    "plan_thinking",
    "respeed_script",
    "save_script",
    "simulate_typing",
    "with_record_controls",
]

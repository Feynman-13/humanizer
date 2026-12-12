"""Generate the self-contained showcase page from a real replay script.

Run from the repository root:
    python showcase/build_showcase.py

The generated ``showcase/index.html`` embeds the script data, so it opens from
file:// with no server and no network access.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from humanizer.replay import compile_script, plan_thinking

HERE = Path(__file__).resolve().parent
TEXT = (
    "Additionally, it is important to note that good writing leaves a trace. "
    "However, a replayed keystroke timeline shows real hesitation and correction."
)


def build_demo() -> dict:
    plan = plan_thinking(TEXT, seed=7)
    thoughts = list(plan.thoughts)
    for index, thought in enumerate(thoughts):
        if len(thought.span.split()) >= 4:
            thoughts[index] = replace(thought, revise=True)
            break
    plan = replace(plan, thoughts=tuple(thoughts))
    script = compile_script(TEXT, plan, seed=7, speed=1.0, with_obs=True)

    actions = []
    for action in script.actions:
        actions.append(
            {
                "kind": action.kind,
                "label": action.label,
                "pause": action.pause_ms,
                "control": action.control,
                "activity": action.activity,
                "strokes": [[s.key, s.delay_ms] for s in action.strokes],
            }
        )
    return {
        "text": TEXT,
        "seed": script.seed,
        "speed": script.speed,
        "total": script.total_ms,
        "actions": actions,
    }


def main() -> None:
    demo = build_demo()
    data = json.dumps(demo, ensure_ascii=False, separators=(",", ":"))
    template = (HERE / "index.template.html").read_text(encoding="utf-8")
    token = "/*__DEMO_DATA__*/"
    if token not in template:
        raise SystemExit("template is missing the demo data token")
    html = template.replace(token, "const DEMO = " + data + ";")
    (HERE / "index.html").write_text(html, encoding="utf-8")

    # GitHub Pages serves the static site from /docs on the main branch.
    docs = HERE.parent / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "index.html").write_text(html, encoding="utf-8")

    (HERE / "demo-script.json").write_text(
        json.dumps(demo, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"built showcase/index.html and docs/index.html: "
        f"{len(demo['actions'])} actions, {demo['total'] / 1000:.1f}s timeline"
    )


if __name__ == "__main__":
    main()

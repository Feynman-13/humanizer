# Humanizer

**A detection-aware rewriting engine for machine-sounding English prose.**

[![CI](https://github.com/Feynman-13/humanizer/actions/workflows/ci.yml/badge.svg)](https://github.com/Feynman-13/humanizer/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

`humanizer` takes flat, template-heavy AI prose and gives it the irregular shape
of something a person actually wrote. The default engine runs locally with zero
dependencies: no account, no API key, no network call. An optional
OpenAI-compatible backend handles the cases a rule engine cannot reach.

```
risk 50.0 -> 10.4   |   perplexity 0.75 -> 1.00   |   burstiness 0.16 -> 0.75
```

![Animated writing replay showcase](showcase/preview.gif)

A self-contained visual showcase lives in
[`showcase/index.html`](showcase/index.html) — open it directly in a browser,
no server needed. Its animation is driven by a real compiled replay script;
regenerate it with `python showcase/build_showcase.py`. The [`docs/`](docs/index.html)
copy is the source for the GitHub Pages deployment once Pages is enabled.

Those numbers come from the bundled `examples/sample_input.txt` and the tool's
own four-signal heuristic. They are reproducible with `--seed 7`:

```bash
python -m humanizer examples/sample_input.txt --seed 7 --intensity 0.85
```

## Why another humanizer

Most open-source "AI text humanizers" are a synonym list with a single pass.
That approach leaves the giveaway templates intact, mangles code blocks and
URLs, produces the same output for the same input every time, and has no way to
tell whether the rewrite actually helped.

This one is built differently:

- **Detection-aware search.** It generates several candidate rewrites from
  different seeds and keeps the one that scores best on a four-signal proxy.
- **Protected spans.** Inline code, fenced blocks, Markdown links, HTML tags
  and bare URLs are masked before rewriting and restored byte-for-byte.
- **Measured, not asserted.** Every run prints a before/after risk score,
  perplexity proxy, burstiness and an edit ledger. `--json` gives the same
  data as machine-readable output.
- **Deterministic on request.** Pass `--seed` for a reproducible result; leave
  it off for a fresh draw each run.
- **Auditable.** Pure functions, typed data classes, small modules, 47 unit
  tests. Every core transform carries a comment explaining *why* it exists.
- **Zero mandatory dependencies.** Standard library only. Python 3.10+.

## Install

```bash
git clone https://github.com/Feynman-13/humanizer.git
cd humanizer
python -m pip install -e .
```

Editable install is optional; `python -m humanizer` works straight from the
checkout. No requirements are pulled in unless you install the optional test
extra:

```bash
python -m pip install -e '.[dev]'
python -m unittest discover -s tests -v
```

## Desktop app

Prebuilt Windows and macOS packages are attached to `desktop-v*` releases. See
[`docs/desktop.md`](docs/desktop.md) for download, first-run permissions and
build-from-source steps. From a checkout:

```bash
python -m pip install -e '.[desktop]'
humanizer-studio             # tabs: Humanize + Replay Studio
humanizer-studio --text essay.txt --tab replay
```

## CLI

```bash
# stdin -> stdout; the report goes to stderr so pipes stay clean
cat essay.txt | python -m humanizer > rewritten.txt

# file in, file out, fixed seed, high intensity
python -m humanizer essay.txt -o clean.txt --seed 7 --intensity 0.85

# score text without rewriting it
python -m humanizer essay.txt --score

# machine-readable report
python -m humanizer essay.txt --json 2> report.json

# unified diff on stderr; rewritten text still goes to stdout
python -m humanizer essay.txt --diff

# iterate until the risk score stops moving
python -m humanizer essay.txt --budget 20 --max-passes 4

# rewrite a whole directory
python -m humanizer --batch drafts/ --out-dir rewritten/
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `-i, --intensity` | `0.72` | Edit aggressiveness, clamped to `0..1` |
| `--seed` | random | Deterministic candidate generation |
| `--candidates` | `5` | Rewrites generated per paragraph; best score wins |
| `--target-burstiness` | `0.72` | How eagerly sentence lengths are varied |
| `--no-colloquial` / `--no-opinions` / `--no-rhythm` / `--no-punctuation` | on | Disable individual transforms |
| `--llm` | off | Use an OpenAI-compatible backend instead of local rules |
| `--model`, `--base-url` | provider default | Backend configuration |
| `--score`, `--diff`, `--json` | off | Analysis / diff / structured report |
| `--budget`, `--max-passes` | `None`, `3` | Iterative refinement with an optional score ceiling (no cap by default) |
| `--batch`, `--out-dir` | — | Directory mode |
| `-q, --quiet` | off | Suppress the stderr report |

## Python API

```python
from humanizer import humanize, HumanizeConfig, measure
from humanizer.detector import simulate_detectors

text = open("essay.txt", encoding="utf-8").read()

config = HumanizeConfig(
    intensity=0.85, seed=7, candidates=8,
    protected_patterns=[r"\bSKU-\d+\b", r"@\w+\b"],  # extra spans to leave untouched
)
result = humanize(text, config)

print(result.text)                 # rewritten prose
print(result.risk_drop)            # e.g. 40.1
print(result.applied)              # {'lexical': 13, 'contractions': 1, ...}
print(measure(result.text).as_dict())
print(simulate_detectors(result.text))
```

`humanize()` never mutates its input and returns a frozen `HumanizeResult`.
Protected spans survive the round trip; `result.text` differs from the input
only where a rule actually fired.

## How it works

1. **Protect.** Fenced and inline code, Markdown links, HTML tags, URLs and
   any `HumanizeConfig.protected_patterns` regexes are replaced with opaque
   placeholders (Python API only; there is no `--protect` CLI flag).
2. **Segment.** Text is split on blank lines so headers, lists and paragraphs
   are rewritten independently.
3. **Transform.** Four pure functions run in sequence:
   - `replace_ai_phrases` — swaps ~40 known machine templates (`furthermore`,
     `navigate the complexities of`, `it is important to note that`, ...) for
     part-of-speech-matched colloquial equivalents.
   - `contract` — formal pairs to contractions (`it is` -> `it's`).
   - `shape_rhythm` — splits long sentences at commas, welds short ones with
     connectors, and drops the occasional interjection. This targets
     burstiness, which matters more than word choice.
   - `inject_voice` / `vary_punctuation` — first-person stance and em-dash /
     semicolon variation.
4. **Score.** `measure()` computes a four-signal proxy: lexical choice, type
   variety, word rarity and template-phrase density. Burstiness is the standard
   deviation of sentence length normalised by its mean. The two combine into a
   0-100 risk score.
5. **Search.** Steps 1-4 repeat with `candidates` different seeds; the lowest
   risk candidate wins. `--budget` feeds the winner back for another pass until
   the score plateaus.

The scoring function is a heuristic, not a trained classifier. It exists to
rank candidates against each other, not to predict any particular vendor's
verdict. `detector.py` provides three clearly labelled *simulated* profiles for
illustration; it never calls an external detector.

## Optional LLM backend

```bash
export OPENAI_API_KEY=sk-...
python -m humanizer essay.txt --llm --model gpt-4o-mini
# any OpenAI-compatible endpoint:
python -m humanizer essay.txt --llm --base-url http://localhost:11434/v1 --model llama3
```

Only `urllib.request` from the standard library is used. The system prompt in
`humanizer/llm.py` asks the model to preserve facts and technical terms while
breaking sentence-length uniformity. Missing credentials raise a clear
`RuntimeError`; the local engine remains the default.

## Writing-replay forger

The text rewriter above changes the *product*. This tool changes the *process*:
it types a finished document into Word the way a person would — thinking in
chunks, stalling at paragraph boundaries, hesitating over exact figures, making
an occasional typo and backspacing it — so a keystroke timeline or an OBS
recording shows ordinary human composition instead of a paste.

```bash
pip install -e '.[replay]'          # pyautogui + websocket-client
```

A sample document is at `examples/replay_demo.txt`. Three-step workflow: compile
once, review it, then run it:

```bash
# 1. see the simulated thinking process and the timed timeline
python -m humanizer.replay essay.txt --thoughts --dry-run

# 2. compile a reproducible script to disk
python -m humanizer.replay essay.txt -o replay.json --seed 7 --speed 1.1

# 3. put the cursor in Word, then execute; --obs drives the recorder too
python -m humanizer.replay --from-script replay.json --focus-title "Word" --obs
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--llm` | off | analyse the thinking process with an OpenAI-compatible model |
| `--model`, `--base-url` | provider default | model endpoint for `--llm` |
| `--seed` | random | reproduce the exact pauses, typos and corrections |
| `--speed` | `1.0` | global time multiplier; `1.3` is 30% faster |
| `--thoughts` | off | print each simulated thought, hesitation score and span |
| `--dry-run` | off | render the timeline without sending keystrokes |
| `-o, --output` | — | save the compiled script as JSON |
| `--from-script` | — | execute a saved script instead of planning again |
| `--obs` | off | start/stop OBS recording around the replay |
| `--obs-url`, `--obs-password` | `ws://localhost:4455`, `OBS_WS_PASSWORD` | OBS WebSocket v5 credentials |
| `--focus-title` | — | raise a window by title substring before typing |
| `--countdown` | `3.0` | seconds before typing starts |

### Visual editor

The same engine has a Tkinter desktop editor — source text, thought stream,
timeline and replay controls in one window:

```bash
humanizer-replay-gui                        # installed entry point
python -m humanizer.replay.gui --text essay.txt
```

The left pane edits the document, seed, speed, AI-thinking toggle, Word window
title and OBS connection. **Analyze / compile** rebuilds the plan; the thought
table lists every simulated cognitive unit, and double-clicking a row edits its
hesitation coefficient before recompiling. The right pane draws the timeline:
orange = hesitation, blue = typing burst, purple = non-typing activity,
green = OBS control. Its ruler is
calibrated in seconds, the coloured strip is click-to-seek, and the red playhead
tracks the active beat during a run. **Preview timeline** sends no keystrokes;
**Start replay** sends real ones on a worker thread and **Stop** interrupts
between keystrokes. Analysis and OBS connection also run off the UI thread, so
an LLM timeout or an unreachable OBS cannot freeze the window. Editing the
source or changing seed/speed/OBS marks the script stale: click **Analyze /
compile** again before replaying. Non-ASCII text is pasted via the clipboard,
since `pyautogui.write()` only handles keyboard characters. Loading a saved
script restores its speed and OBS toggle; on the CLI, `--from-script --speed`
rescales a saved timeline and `--from-script --obs` inserts record controls when
the saved script has none.

**How the timing works.** The document is split into thought units at
paragraph, sentence and clause boundaries — Chinese and Japanese punctuation
splits without requiring a following space. Each unit gets a cognitive label
and a hesitation score; the model draws a pause from a skewed range — clause
280–820 ms, sentence 720–2200 ms, paragraph 2–6.2 s — scaled by hesitation.
Keystroke intervals average ~95 ms for a lowercase letter, 135 ms for a capital
and 175 ms for punctuation, with log-normal jitter; common bigrams like `th`
and `he` run about 22% faster. About one clause in eight gets a real correction:
a dropped or doubled letter is typed, noticed after ~420 ms, erased with a run
of backspaces, then retyped. Non-typing beats break up the stream: every sixth
thought adds a small relative cursor drift that is restored afterwards, and
every thirteenth adds a 0.9–2.6 s glance away from the screen. The compiled
script records every keystroke and its delay, so `--dry-run` shows exactly what
a recording would contain.

With `--llm`, the model returns a JSON thought stream whose spans must
reconstruct the input byte-for-byte; an invalid or unavailable model response
falls back to the local heuristic. OBS control uses its WebSocket v5
`StartRecord`/`StopRecord` requests and needs `websocket-client` plus a running
OBS with WebSocket enabled.

```python
from humanizer.replay import plan_thinking, compile_script, execute

text = open("essay.txt", encoding="utf-8").read()
plan = plan_thinking(text, use_llm=True)
replay = compile_script(text, plan, seed=7)
execute(replay, dry_run=True)   # drop dry_run to type for real
```

## Honest limits

- Local rewriting cannot fix bad argument structure, invented facts or a
  source that is already well written.
- The risk score and detector estimates are proxies. Treat them as a way to
  compare drafts, not as a guarantee.
- Heavy `--intensity` can make formal writing sound chatty. `--no-colloquial`
  and `--no-opinions` keep the register closer to the original.
- Non-English text passes through unchanged except for contractions and
  template rules that happen to match.

## Layout

```
humanizer/
  config.py       configuration data class
  patterns.py     phrase templates, contractions, protected-span regex
  metrics.py      four-signal scoring and risk calculation
  transforms.py   pure rewrite functions
  engine.py       protect -> segment -> transform -> score -> select
  detector.py     simulated detector profiles
  llm.py          optional OpenAI-compatible backend
  cli.py          argument parsing, reports, batch mode
tests/            98 unittest cases
examples/         sample input and recorded before/after output
```

## Test

```bash
python -m unittest discover -s tests -v
# 98 tests, ~0.5 s, no network, no API key
```

## License

MIT. See [LICENSE](LICENSE).

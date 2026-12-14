# 发布文案

## GitHub Release

标题：`Humanizer Studio 0.6.0 — desktop app for Windows and macOS`

正文：

> One window, two jobs: rewrite machine-sounding English prose, then compile the result into a timed writing replay.
>
> - Local rewriting engine, zero dependencies, no API key.
> - Detection-aware search across multiple candidates with protected code/URLs/links.
> - Replay Studio: thought pauses, realistic keystroke intervals, occasional corrections, mouse drift, OBS record controls.
> - Windows single-file EXE and macOS `.app` bundle included.
>
`risk 50.0 → 10.4` on the bundled sample with `--seed 7`. 65 tests, ~0.38s.

## Product Hunt

Tagline: `Local writing humanizer with real keystroke replay`

Description:

> Humanizer turns flat AI prose into something with irregular human rhythm — locally, with no account and no API key. It scores candidate rewrites against four writing signals, protects code and links byte-for-byte, and ships a desktop app that can replay the result as a timed Word typing session with pauses, corrections and OBS control.

First comment:

> I built this because most "humanizers" are synonym lists. They leave the template intact and mangle URLs. This one generates several candidates, scores them, and keeps the best. The replay side was born from hating paste-only screen recordings: it compiles a real script with thought pauses and the occasional typo-plus-backspace. Local engine has zero dependencies; the desktop build is PyInstaller/Tk. Feedback on the rewrite quality and replay realism is welcome.

Topics: `Developer Tools`, `Productivity`, `Writing`, `Open Source`, `Artificial Intelligence`.

## Show HN

标题：`Show HN: Humanizer – local AI-text rewriting with a real keystroke replay timeline`

正文：

> I wanted two things from one tool: make machine-sounding English less template-shaped, and produce screen recordings where the typing actually looks like typing.
>
> The rewriting engine runs locally with zero dependencies. It generates several candidates, scores them on four writing signals, and keeps the best one. Inline code, fenced blocks, Markdown links, HTML tags and URLs are masked and restored byte-for-byte.
>
> The replay side compiles a deterministic script: thought-unit pauses from skewed ranges, keystroke intervals with log-normal jitter, common bigram speedups, occasional typo-then-backspace, mouse drift, and OBS start/stop control. `--dry-run` prints the exact script; the GUI lets you edit hesitation per thought unit and scrub the timeline.
>
> Numbers on the bundled sample with `--seed 7`: risk 50.0 → 10.4, perplexity 0.75 → 1.00, burstiness 0.16 → 0.75. 65 tests, ~0.38s. MIT.
>
> Repo: https://github.com/Feynman-13/humanizer
> 19.7s animated demo: https://raw.githubusercontent.com/Feynman-13/humanizer/main/showcase/preview.gif

## Reddit 模板

### r/programming / r/opensource

标题：`I built a local text humanizer that scores rewrites and replays them as a real keystroke timeline`

正文：

> No API key, no network for the default engine. It masks protected spans before rewriting, generates candidates from different seeds, and keeps the one with the best proxy score. The replay compiler emits per-key delays, pauses, corrections and OBS control points; the GUI shows the timeline and lets you edit hesitation per thought unit.
>
> 65 tests. Windows EXE and macOS app bundle are on the releases page.

### r/writing / r/editing

标题：`A tool that makes AI-sounding prose less template-y — and shows the "thinking" timeline`

正文：

> It is not a synonym spinner. It rewrites rhythm and sentence shape, and it protects code, links and quoted text. The replay preview is useful for noticing where a paragraph feels too smooth.

### r/Productivity / r/OBS

标题：`OBS-controlled typing replay for realistic screen recordings`

正文：

> Compiles a script with realistic pauses, keystroke jitter, occasional backspaces and mouse drift, then starts/stops OBS recording. Dry-run mode shows the whole script before any key is sent.

## X / Twitter 线程

1. `Most AI-humanizer tools are synonym lists. They leave the template intact and break URLs. So I built one that searches candidates, scores them on four writing signals, and protects code/links byte-for-byte.`
2. `risk 50.0 → 10.4 / perplexity 0.75 → 1.00 / burstiness 0.16 → 0.75 on the bundled sample, reproducible with --seed 7. Local engine, zero deps, no API key.`
3. `It also compiles a writing replay: skewed thought pauses, log-normal keystroke jitter, common-bigram speedups, occasional typo + backspace, mouse drift, OBS control.`
4. `0.6.0 ships a desktop app: rewrite tab + replay studio tab, Windows EXE and macOS .app. 65 tests in 0.38s. MIT.`
5. `Repo + 19.7s demo: https://github.com/Feynman-13/humanizer`

## LinkedIn

标题：`我把“降 AI 味”和“拟真打字录屏”塞进了一个本地桌面工具`

正文：

> 默认引擎零依赖、无账号、无 API Key。改写时生成多个候选，用四项写作信号评分取优；代码、链接、Markdown 结构按字节保护。
>
> 回放侧编译出逐键时间线：思考停顿、击键抖动、常见二元组加速、偶发打错再退格、鼠标漂移、OBS 录制控制。0.6.0 提供 Windows 单文件 EXE 和 macOS 程序包。
>
> 65 个测试，MIT。仓库：https://github.com/Feynman-13/humanizer

## 中文社区

### 知乎回答/文章开头

> 直接说结论：没有哪种改写能保证过所有检测器。能做的是让文本的节奏不再像模板——句子长短交错、停顿位置不规则、偶尔自我修正。我把这套逻辑做成了一个本地工具，并用四项代理指标比较改写前后的变化。

### B站视频标题备选

- `我用代码模拟了“边想边打字”，录屏终于不像粘贴了`
- `把 AI 味英文改成 human-written：零依赖本地工具实测`
- `OBS 自动录制 + 拟真击键：写作回放器 0.6.0 演示`

### 公众号摘要

> 一个本地运行的英文改写引擎，外加能把成稿按真实击键节奏“打”进 Word 的回放器。没有账号，没有 API Key，65 个测试，0.38 秒跑完。

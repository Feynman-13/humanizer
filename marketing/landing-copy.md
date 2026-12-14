# 落地页文案

## SEO

Title: `Humanizer Studio — Local AI Text Humanizer & Writing Replay`

Description: `Local, zero-dependency rewriting engine for machine-sounding English prose. Score candidates on four writing signals and replay the result as a real keystroke timeline. Windows EXE and macOS app.`

Keywords: `ai text humanizer, humanize ai text, writing replay, keystroke simulator, local writing tool, perplexity burstiness, OBS typing replay`

## Hero

H1: `让 AI 文本有人写的节奏`

副标题：`本地改写 + 拟真击键回放。零依赖、无账号、无 API Key。`

指标条：
`risk 50.0 → 10.4` · `perplexity 0.75 → 1.00` · `burstiness 0.16 → 0.75` · `98 tests / ~0.5s`

CTA 主按钮：`下载桌面版` → GitHub Releases
CTA 次按钮：`看 7.6 秒演示 GIF` → `showcase/preview.gif`（GIF 播放约 7.6 秒；19.7 秒是回放脚本时间线，不是 GIF 时长）
第三链接：`在 GitHub 看源码` → 仓库首页

## 三个卖点

### 1. 改写不是同义词替换

生成多个候选，用四项写作信号打分取优。代码、链接、Markdown 结构和 HTML 标签先遮罩，再按字节还原。seed 固定即可复现同一结果。

### 2. 回放有真实的停顿和纠错

按段落/句子/从句切思考单元，停顿从偏态区间抽取；击键间隔带对数正态抖动，常见二元组更快；每八个从句左右出现一次打错再退格；每第六个单元一次鼠标漂移。编译后的脚本逐键可查。

### 3. 一个窗口，两件事

桌面版把改写和回放放进同一窗口。改完直接送到回放页，不用复制、不用落盘。Windows 提供单文件 EXE，macOS 提供 `.app`。

## 对比表

| 维度 | 在线 humanizer | 同义词替换器 | Humanizer Studio |
| --- | --- | --- | --- |
| 原文是否上传 | 是 | 多数否 | 否 |
| 是否保护代码/链接 | 少数 | 否 | 是，按字节还原 |
| 是否比较多个候选 | 否 | 否 | 是 |
| 是否有可复现 seed | 否 | 否 | 是 |
| 是否有击键时间线 | 否 | 否 | 是，可编辑、可 dry-run |
| 是否需要 API Key | 多数是 | 否 | 否 |
| 桌面版 | 否 | 少数 | Windows + macOS |

## 使用路径

```bash
python -m pip install -e .
python -m humanizer essay.txt --seed 7 --intensity 0.85
python -m humanizer.replay --dry-run essay.txt
```

桌面版：`pip install -e '.[desktop]'` 后运行 `humanizer-studio`。

## FAQ

**改写会破坏代码或链接吗？** 不会。行内代码、代码围栏、Markdown 链接、HTML 标签和裸 URL 在改写前被遮罩，结束后逐字节还原。

**能保证通过某个检测器吗？** 不能。风险分和检测器估计是代理值，用途是比较不同草稿，不是承诺。

**回放会真的发送按键吗？** `Preview timeline` 和 `--dry-run` 不发送任何按键；`Start replay` 在 Word 窗口聚焦后发送真实击键，随时可停止。

**macOS 为什么要授权？** 回放需要辅助功能权限发送按键，需要自动化权限激活 Word 等目标窗口。改写本身不需要这些权限。

**是否必须联网？** 默认引擎不需要网络。只有显式开启 LLM 后端或 OBS WebSocket 时才连接对应服务。

## 页脚

`MIT · Python 3.10+ · 98 tests · Windows + macOS`

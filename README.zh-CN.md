# Humanizer — AI 文本人性化引擎

把机器腔的英文改写成人写的样子。默认引擎纯本地、零依赖，不联网、不需要账号或 API Key；需要更强改写时可以切到 OpenAI 兼容后端。

```
风险分 50.0 -> 10.4    困惑度代理 0.75 -> 1.00    句长突发性 0.16 -> 0.75
```

![动态写作回放展示](showcase/preview.gif)

独立展示页在 [`showcase/index.html`](showcase/index.html)，直接用浏览器打开即可，不需要起服务。页面里的动画由真实编译出的 replay 脚本驱动；用 `python showcase/build_showcase.py` 可以重新生成。[`docs/`](docs/index.html) 是 GitHub Pages 的部署源，开启 Pages 后即可发布。

上面的数字来自仓库自带的 `examples/sample_input.txt`，用下面的命令可复现：

```bash
python -m humanizer examples/sample_input.txt --seed 7 --intensity 0.85
```

## 为什么再做一套

开源社区里的“AI humanizer”大多是同义词替换加单遍扫描：模板句还在，代码块和链接被改坏，同样的输入永远得到同样的输出，也没有任何指标能说明改写是否真的有效。

这个工具换了一套做法：

- **面向检测搜索**：用不同种子生成多个候选，保留四信号评分最低的一个。
- **保护段落**：行内代码、代码块、Markdown 链接、HTML 标签和裸 URL 先遮罩，改完逐字节还原。
- **可测量**：每次运行都输出改写前后的风险分、困惑度代理、句长突发性和编辑明细；`--json` 输出结构化报告。
- **可复现**：`--seed` 固定结果；不给种子则每次重新抽样。
- **可读**：纯函数、类型化数据类、小模块、98 个单元测试；核心变换都有说明“为什么”的注释。
- **零强制依赖**：仅用标准库，Python 3.10+。

## 安装

```bash
git clone https://github.com/Feynman-13/humanizer.git
cd humanizer
python -m pip install -e .
```

`pip install -e .` 可跳过，直接在目录里 `python -m humanizer` 就能跑。测试额外依赖：

```bash
python -m pip install -e '.[dev]'
python -m unittest discover -s tests -v
```

## 桌面版

`desktop-v*` 的 Release 附带 Windows 与 macOS 预构建包，下载、首次运行权限和源码打包步骤见 [`docs/desktop.md`](docs/desktop.md)。从源码运行：

```bash
python -m pip install -e '.[desktop]'
humanizer-studio             # 两个标签：改写 + 写作轨迹回放
humanizer-studio --text essay.txt --tab replay
```

## 命令行

```bash
# 标准输入输出；报告走 stderr，管道保持干净
cat essay.txt | python -m humanizer > rewritten.txt

# 文件到文件，固定种子，高强度
python -m humanizer essay.txt -o clean.txt --seed 7 --intensity 0.85

# 只评分不改写
python -m humanizer essay.txt --score

# 结构化报告
python -m humanizer essay.txt --json 2> report.json

# 统一 diff 写到 stderr；改写文本仍在 stdout
python -m humanizer essay.txt --diff

# 迭代到分数不再下降
python -m humanizer essay.txt --budget 20 --max-passes 4

# 批量处理目录
python -m humanizer --batch drafts/ --out-dir rewritten/
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `-i, --intensity` | `0.72` | 改写强度，`0..1` |
| `--seed` | 随机 | 固定候选生成种子 |
| `--candidates` | `5` | 每段生成的候选数，取最优者 |
| `--target-burstiness` | `0.72` | 句长变化激进度 |
| `--no-colloquial` / `--no-opinions` / `--no-rhythm` / `--no-punctuation` | 开启 | 关闭单个变换 |
| `--llm` | 关闭 | 用 OpenAI 兼容后端替代本地规则 |
| `--model`, `--base-url` | 服务商默认 | 后端配置 |
| `--score`, `--diff`, `--json` | 关闭 | 分析 / diff / 结构化报告 |
| `--budget`, `--max-passes` | `None`, `3` | 带可选分数上限的迭代改写（默认不设上限） |
| `--batch`, `--out-dir` | — | 目录模式 |
| `-q, --quiet` | 关闭 | 不输出 stderr 报告 |

## 工作流程

1. **保护**：遮罩代码块、行内代码、Markdown 链接、HTML 标签、URL，以及 Python API `HumanizeConfig.protected_patterns` 指定的模式（命令行没有 `--protect` 参数）。
2. **分段**：按空行切分，标题、列表和段落各自处理。
3. **变换**：四个纯函数依次执行：
   - `replace_ai_phrases` — 约 40 条机器模板（`furthermore`、`navigate the complexities of`、`it is important to note that`……）替换为词性匹配的口语表达。
   - `contract` — 正式形式转缩写（`it is` → `it's`）。
   - `shape_rhythm` — 在逗号处拆长句、用连接词焊短句、偶尔插入口语插入语。句长突发性比单词选择更影响检测结果。
   - `inject_voice` / `vary_punctuation` — 第一人称立场和破折号/分号变化。
4. **评分**：`measure()` 计算四信号代理——词汇选择、词类多样性、词频稀有度和模板短语密度；突发性是句长的变异系数。两者合成 0-100 风险分。
5. **搜索**：以 `candidates` 个不同种子重复步骤 1-4，取风险最低者。`--budget` 把胜出者反馈回来迭代，直到分数不再变化。

评分函数是启发式，不是训练出来的分类器，只用于在候选之间排序，不承诺任何厂商的判定结果。`detector.py` 里的三个“检测器”是明确标注的本地模拟档位，不调用外部服务。

## Python API

```python
from humanizer import humanize, HumanizeConfig, measure
from humanizer.detector import simulate_detectors

text = open("essay.txt", encoding="utf-8").read()
config = HumanizeConfig(
    intensity=0.85, seed=7, candidates=8,
    protected_patterns=[r"\bSKU-\d+\b", r"@\w+\b"],  # 额外保护、不参与改写的片段
)
result = humanize(text, config)

print(result.text)
print(result.risk_drop)             # 例如 40.1
print(result.applied)               # {'lexical': 13, 'contractions': 1, ...}
print(measure(result.text).as_dict())
print(simulate_detectors(result.text))
```

`humanize()` 不改输入，返回冻结的 `HumanizeResult`；受保护段落原样保留。

## 可选 LLM 后端

```bash
export OPENAI_API_KEY=sk-...
python -m humanizer essay.txt --llm --model gpt-4o-mini
# 任意 OpenAI 兼容端点：
python -m humanizer essay.txt --llm --base-url http://localhost:11434/v1 --model llama3
```

只使用标准库 `urllib.request`；`humanizer/llm.py` 里的系统提示要求模型保留事实和技术术语，同时打破句长的均匀性。凭据缺失时抛出明确的 `RuntimeError`，本地引擎仍是默认选项。

## 写作回放伪造（writing replay）

上面的改写器改的是**结果**。这个工具改的是**过程**：它把一篇成稿像人一样逐字敲进 Word——按思路分段、在段落边界停顿、碰到数字犹豫、偶尔打错再退格改掉——于是按键时间线和 OBS 录屏里呈现的是正常的真人码字过程，而不是一次粘贴。

```bash
pip install -e '.[replay]'          # pyautogui + websocket-client
```

三步流程：先编译，再审阅，最后执行。

```bash
# 1. 看模拟思考过程和带时间的回放时间线
python -m humanizer.replay essay.txt --thoughts --dry-run

# 2. 编译成可复现的脚本落到磁盘
python -m humanizer.replay essay.txt -o replay.json --seed 7 --speed 1.1

# 3. 把光标放进 Word，执行；--obs 同时控制录屏
python -m humanizer.replay --from-script replay.json --focus-title "Word" --obs
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--llm` | 关闭 | 用 OpenAI 兼容模型分析思考过程 |
| `--model`, `--base-url` | 服务商默认 | `--llm` 的模型端点 |
| `--seed` | 随机 | 复现完全相同的停顿、打错与更正 |
| `--speed` | `1.0` | 全局时间倍率，`1.3` 表示快 30% |
| `--thoughts` | 关闭 | 打印每条模拟思考、犹豫分和文本片段 |
| `--dry-run` | 关闭 | 只渲染时间线，不发送按键 |
| `-o, --output` | — | 把编译好的脚本存成 JSON |
| `--from-script` | — | 执行已保存的脚本，不再重新规划 |
| `--obs` | 关闭 | 在回放前后启动/停止 OBS 录制 |
| `--obs-url`, `--obs-password` | `ws://localhost:4455`、`OBS_WS_PASSWORD` | OBS WebSocket v5 凭据 |
| `--focus-title` | — | 打字前按标题子串激活窗口 |
| `--countdown` | `3.0` | 开始打字前的等待秒数 |

### 可视化编辑器

同一套引擎带一个 Tkinter 桌面编辑器：原文、思考流、时间轴和回放控制都在一个窗口里。

```bash
humanizer-replay-gui                        # 安装后的入口
python -m humanizer.replay.gui --text essay.txt
```

左栏编辑成稿、seed、速度、AI 思考开关、Word 窗口标题和 OBS 连接；点「Analyze / compile」重建计划，思考表列出每个模拟认知单元，双击某行可修改该处的犹豫系数并重新编译。右栏绘制时间轴：橙色是停顿、蓝色是击键段、紫色是非打字活动、绿色是 OBS 控制点；刻度按秒标注，彩色条可点击定位，红色播放头在回放时跟随当前动作。「Preview timeline」不发送任何按键，「Start replay」用工作线程发送真实按键，「Stop」在按键间隙中断。分析与 OBS 连接同样放在后台线程，LLM 超时或 OBS 连不上都不会冻结窗口。改动正文、seed、速度或 OBS 开关后脚本会标记为过期，重新点「Analyze / compile」才能回放；非 ASCII 字符走剪贴板粘贴，`pyautogui.write()` 只处理键盘字符。载入脚本时会恢复其速度与 OBS 开关；命令行下 `--from-script --speed` 会按新倍率缩放已保存的时间线，`--from-script --obs` 会在脚本缺少控制点时补上录制开关。

**时间模型。** 文档按段落、句子、从句边界切成思考单元（中文标点不需要后随空格即可切分），每个单元带认知标签和犹豫分；停顿从偏态区间抽取——从句 280–820 ms、句子 720–2200 ms、段落 2–6.2 s——再乘以犹豫系数。击键间隔：小写字母约 95 ms、大写 135 ms、标点 175 ms，叠加对数正态抖动；`th`、`he` 这类常见二元组快约 22%。大约每八个从句有一个真实更正：打错一个字母（漏掉或重复），约 420 ms 后“发现”，退格删掉再重打。每第六个思考单元插入一次小幅鼠标漂移（随后复位），每第十三个插入一次 0.9–2.6 s 的移开视线停顿，让录屏不像一次连续粘贴。编译后的脚本记录每一次按键及其延迟，`--dry-run` 显示的就是录屏会包含的全部内容。

开 `--llm` 时，模型返回 JSON 思考流，各片段必须逐字节拼回原文；响应无效或不可用时回退到本地启发式。OBS 控制走 WebSocket v5 的 `StartRecord`/`StopRecord`，需要 `websocket-client` 和已开启 WebSocket 的 OBS。

```python
from humanizer.replay import plan_thinking, compile_script, execute

text = open("essay.txt", encoding="utf-8").read()
plan = plan_thinking(text, use_llm=True)
replay = compile_script(text, plan, seed=7)
execute(replay, dry_run=True)   # 去掉 dry_run 就真正开始打字
```

## 边界

- 本地改写修不了论证结构、事实错误或本来就写得好的原文。
- 风险分和检测器估计都是代理值，用来比较不同草稿，不是保证。
- 强度过高会让正式文本变啰嗦；`--no-colloquial` 和 `--no-opinions` 可以让语域更接近原文。
- 非英文文本基本原样通过，除非碰巧命中收缩规则或模板规则。

## 测试

```bash
python -m unittest discover -s tests -v
# 98 个用例，约 0.5 秒，无网络、无 API Key
```

## 许可

MIT。详见 [LICENSE](LICENSE)。

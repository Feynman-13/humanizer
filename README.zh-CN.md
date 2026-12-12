# Humanizer — AI 文本人性化引擎

把机器腔的英文改写成人写的样子。默认引擎纯本地、零依赖，不联网、不需要账号或 API Key；需要更强改写时可以切到 OpenAI 兼容后端。

```
风险分 50.0 -> 10.4    困惑度代理 0.75 -> 1.00    句长突发性 0.16 -> 0.75
```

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
- **可读**：纯函数、类型化数据类、小模块、24 个单元测试；核心变换都有说明“为什么”的注释。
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

# 统一 diff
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
| `--protect 正则` | — | 追加保护段落模式，可重复 |
| `--llm` | 关闭 | 用 OpenAI 兼容后端替代本地规则 |
| `--model`, `--base-url` | 服务商默认 | 后端配置 |
| `--score`, `--diff`, `--json` | 关闭 | 分析 / diff / 结构化报告 |
| `--budget`, `--max-passes` | `0`, `1` | 带分数上限的迭代改写 |
| `--batch`, `--out-dir` | — | 目录模式 |
| `-q, --quiet` | 关闭 | 不输出 stderr 报告 |

## 工作流程

1. **保护**：遮罩代码块、行内代码、Markdown 链接、HTML 标签、URL，以及 `--protect` 指定的模式。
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
config = HumanizeConfig(intensity=0.85, seed=7, candidates=8)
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

## 边界

- 本地改写修不了论证结构、事实错误或本来就写得好的原文。
- 风险分和检测器估计都是代理值，用来比较不同草稿，不是保证。
- 强度过高会让正式文本变啰嗦；`--no-colloquial` 和 `--no-opinions` 可以让语域更接近原文。
- 非英文文本基本原样通过，除非碰巧命中收缩规则或模板规则。

## 测试

```bash
python -m unittest discover -s tests -v
# 24 个用例，约 0.1 秒，无网络、无 API Key
```

## 许可

MIT。详见 [LICENSE](LICENSE)。

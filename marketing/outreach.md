# 外联与分发

## 目标名单

按优先级建表，字段：`name, handle, channel, topic, angle, contact, sent, replied, result`。

1. 开源工具类：`GitHub Explore`、`Lobste.rs`、`Hacker News`、`Dev.to`、`Hashnode`、`Product Hunt Hunt Club`。
2. 写作/语言类：`r/writing`、`r/editing`、`r/grammar`、`Write for Your Life`、`The Writing Cooperative`、`Language Log` 风格的博主。
3. 效率/录屏类：`r/OBS`、`r/Productivity`、`r/screencasting`、` YouTube 教学频道`、Notion/Obsidian 插件作者。
4. 中文圈：`少数派`、`知乎写作话题`、`B站效率区`、`即刻/微博开源账号`、`公众号“效率工具/AI写作”类作者`。
5. 开发者工具目录：`AlternativeTo`、`Product Hunt`、`SaaSHub`、`Openbase`、`LibHunt`、`StackShare`。

## 首次联系模板（开发者/博主）

主题：`Local text humanizer with a real keystroke replay timeline`

正文：

> I built an MIT-licensed tool that rewrites template-heavy English locally and replays the result as a timed typing session with pauses, corrections and OBS control.
>
> Why it may be relevant to your audience:
> - zero-dependency local engine, no account or API key
> - detection-aware candidate search with protected code/links
> - deterministic replay script with editable thought-unit hesitation
> - Windows EXE and macOS app bundle
>
> 98 tests in ~0.5s. Demo GIF (~7.6s playback; 19.7s is the source replay timeline): https://raw.githubusercontent.com/Feynman-13/humanizer/main/showcase/preview.gif
> Repo: https://github.com/Feynman-13/humanizer
>
> If you cover writing tools or dev utilities, would a short test drive be useful?

## 首次联系模板（中文作者/UP主）

主题：`本地开源“降AI味”工具 + 拟真打字回放，适合做一期实测`

正文：

> 我做了一个本地运行、零依赖的英文改写工具，附带一个能把成稿按真实击键节奏打进 Word 的回放器。
>
> 几个适合做内容的点：改写前后四项指标对比、约 7.6 秒带退格和停顿的演示 GIF（对应的回放脚本时间线为 19.7 秒）、OBS 自动录制、Windows/macOS 桌面版。
>
> 仓库：https://github.com/Feynman-13/humanizer
> 演示 GIF：https://raw.githubusercontent.com/Feynman-13/humanizer/main/showcase/preview.gif
>
> 如果你做效率工具或 AI 写作测评，我可以提供测试文本和 seed。

## 跟进节奏

| 时间点 | 动作 | 内容 |
| --- | --- | --- |
| D0 | 首次联系 | 上方模板，附 GIF 直链，不附件 |
| D3 | 一次跟进 | 给一条具体复现命令：`python -m humanizer examples/sample_input.txt --seed 7 --intensity 0.85` |
| D7 | 价值补充 | 发送 Release 链接或桌面版截图，不重复全文 |
| D14 | 收尾 | 一句话：如果近期不排期，我不再打扰；有反馈随时说 |

同一个联系人最多四次，全部记录在名单表里。回复为“否”的直接标记，不再进第二轮。

## 评论分发

在相关讨论里只发与问题直接相关的部分，不刷同一段文案：

- 讨论“AI 文本检测/改写”：发指标和复现命令。
- 讨论“录屏太假/打字动画”：发回放 GIF 和 `--dry-run` 说明。
- 讨论“本地优先/隐私工具”：发零依赖和桌面版信息。
- 讨论“PyInstaller/Tk 打包”：发 spec、入口脚本和 CI 流程链接。

## 目录提交

| 目录 | 字段重点 |
| --- | --- |
| AlternativeTo | 分类：Writing / AI；替代对象填通用在线 humanizer |
| Product Hunt | tagline、首评、GIF、桌面版截图 |
| LibHunt / Openbase | Python 3.10+、MIT、零依赖、unittest 65 |
| SaaSHub | 关键词用 `writing style transfer`, `keystroke replay` |
| GitHub Topics | `ai-writing`, `text-humanizer`, `writing-assistant`, `keystroke-replay`, `python`, `tkinter`, `pyinstaller`, `obs-studio` |

## 跟踪指标

每日记录：`GitHub stars`、`Release 下载数`、`站点 UV`、`README → 下载转化率`、`Issue 数`、`提及/外链数`。第一周只看前三组，第二周开始看转化率；低于 3% 时换首屏截图和 CTA，不改产品定位。

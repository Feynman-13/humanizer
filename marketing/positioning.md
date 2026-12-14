# 定位与受众

## 一句话定位

本地运行的英文改写引擎 + 写作轨迹回放器。把模板化的 AI 英文改成不规则的人写文本，并可按真实击键、停顿、纠错节奏在 Word 里回放，供录屏使用。

## 核心受众

| 受众 | 痛點 | 我们的钩子 | 落地页 CTA |
| --- | --- | --- | --- |
| 英文内容创作者 / 博客作者 | AI 草稿一眼假，改完仍像模板 | 检测代理评分 + 多候选搜索，不靠同义词替换 | 下载桌面版，粘贴一段试改 |
| 学生 / 非母语写作者 | 在线工具要上传原文，担心泄露；付费 API 麻烦 | 零依赖本地引擎，无账号、无 Key、无网络 | `pip install -e .` 直接跑 |
| SEO / 批量内容团队 | 批量文本形状单一，风格趋同 | seed 可复现，强度/候选数可调，结果可评分比较 | 用 CLI 批量跑 `--candidates` |
| 录屏教学 / 演示作者 | 粘贴式录屏一眼假，缺真实犹豫和纠错 | 思考单元、偏态停顿、偶发退格、鼠标漂移、OBS 控制 | 看 19.7 秒演示 GIF |
| 开源工具爱好者 | 想要能读源码、能离线跑、能自己改的工具 | MIT、65 测试、单文件 EXE、Tk 桌面版 | GitHub Star + Release 下载 |

## 证据链

- `risk 50.0 → 10.4`、`perplexity 0.75 → 1.00`、`burstiness 0.16 → 0.75`，用 `examples/sample_input.txt` 和 `--seed 7` 可复现。
- 65 个测试，全套约 0.38 秒；本地引擎零依赖。
- 0.6.0 桌面版：Windows 单文件 EXE 约 20.5 MB，macOS `.app` 由 CI 产出。
- 回放时间线由真实编译脚本驱动：10 个动作、19.7 秒、含 OBS 控制点。
- MIT 许可，源码在 `Feynman-13/humanizer`。

## 信息层级

1. **先说结果**：改写前后四项指标 + 19.7 秒演示动画。
2. **再说机制**：不是同义词替换；检测代理搜索、受保护片段、真实击键时间线。
3. **然后说可控**：强度、候选数、seed、思考表编辑、速度缩放、OBS。
4. **最后说交付**：CLI、Python API、零依赖本地引擎、Windows/macOS 桌面版。

## 关键词

英文：`ai text humanizer`、`humanize ai text`、`bypass ai detector`、`writing style transfer`、`keystroke replay`、`typing simulator`、`local llm writing tool`、`perplexity burstiness`、`content authenticity`、`pyinstaller tkinter app`。

中文：`AI 文本改写`、`降 AI 味`、`写作轨迹回放`、`拟真打字`、`录屏打字动画`、`本地文本处理`、`开源写作工具`、`AI 检测绕过`、`OBS 自动录制`、`桌面版打包`。

## 渠道优先级

| 优先级 | 渠道 | 目标 | 转化路径 |
| --- | --- | --- | --- |
| 1 | GitHub Release + README GIF | 搜索流量、直接下载 | 搜索 → README → 下载 EXE / `pip install` |
| 2 | Product Hunt | 首批上千曝光 | 落地页 → GitHub → Release |
| 3 | Show HN | 技术受众、反馈和 Star | HN 帖 → GitHub → issue 讨论 |
| 4 | Reddit 垂直版块 | 真实使用者 | 教程帖 → README → CLI |
| 5 | X / LinkedIn 线程 | 持续曝光 | 短视频/GIF → 线程 → 链接 |
| 6 | B站 / 知乎 / 公众号 | 中文用户 | 演示视频 → 仓库链接 |
| 7 | Dev.to / Hashnode / 少数派 | SEO 长尾 | 教程文章 → 仓库 |

## 转换漏斗

`看到 GIF/指标` → `打开仓库` → `README 首屏看到可复现命令` → `下载桌面版或 pip install` → `跑自己的文本` → `Star / Issue / PR`。每个环节只留一个 CTA，不要在 README 首屏塞三个链接。

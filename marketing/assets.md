# 素材清单与制作命令

## 必备素材

| 文件 | 用途 | 规格 |
| --- | --- | --- |
| `showcase/preview.gif` | README 首屏、论坛帖、Product Hunt | 7.6s 回放动画（960×420、84 帧；对应脚本时间线 19.7s），当前仓库已有 |
| `marketing/shots/desktop-rewrite.png` | 落地页、Release、DM | 1440×900，桌面版改写页，显示四项指标 |
| `marketing/shots/desktop-replay.png` | 落地页、Release | 1440×900，回放页时间轴 + 思考表 |
| `marketing/shots/cli-diff.txt` | 文档与帖子 | 固定 seed 7 的前后对照 |
| `marketing/video/replay-compare.mp4` | B站 / X 短视频 | 3 分钟，普通粘贴 vs 回放并排 |

截图统一深色主题，窗口标题保留 `Humanizer Studio 0.6.1`，不裁掉状态栏。GIF 直链用于外帖，避免平台二次压缩。

## 刷新 GIF 和可复现数据

```bash
python showcase/build_showcase.py   # 重新生成 demo-script.json + 两份 index.html
python showcase/build_preview.py    # 用 demo-script.json 重新生成 preview.gif
python -m humanizer examples/sample_input.txt --seed 7 --intensity 0.85 > marketing/shots/cli-diff.txt
```

## 3 分钟视频脚本

| 时间 | 画面 | 口播/字幕 |
| --- | --- | --- |
| 0:00–0:15 | AI 草稿粘贴进 Word，瞬间出现 | “这是大多数演示录屏的样子——粘贴，不是打字。” |
| 0:15–0:35 | 同一段文字用回放器逐字打出，出现停顿和退格 | “同一段文字，加上思考停顿、击键抖动和一次真实纠错。” |
| 0:35–1:00 | 桌面版改写页，点 Rewrite，指标变化 | “先改文本：本地引擎生成多个候选，按四项信号取优。” |
| 1:00–1:30 | 思考表双击改犹豫系数，重新编译 | “每个思考单元的犹豫都能改，时间轴立刻重画。” |
| 1:30–2:10 | `--dry-run` 输出逐键脚本 | “编译后的脚本逐键可查，发送前就能看到全部内容。” |
| 2:10–2:40 | OBS 开始/结束控制点，速度缩放 | “OBS 自动控制，速度可缩放，脚本保存后能恢复设置。” |
| 2:40–3:00 | 仓库首页、Release 下载、指标条 | “MIT，零依赖本地引擎，Windows 和 macOS 桌面版。” |

## 仓库首屏检查

- README 首屏保留 `preview.gif`、四项指标、一条复现命令。
- 仓库 Topics：`ai-writing`、`text-humanizer`、`writing-assistant`、`keystroke-replay`、`python`、`tkinter`、`pyinstaller`、`obs-studio`。
- Release 上传 `Humanizer-Studio-Windows.zip` 和 `Humanizer-Studio-macOS.zip`，说明里写清首次运行权限。
- GitHub Pages 若未启用，手动进 Settings → Pages → Source → GitHub Actions；之前 workflow 里的 `enablement: true` 无法通过 `GITHUB_TOKEN` 创建站点。
- 站点 `docs/index.html` 和 `showcase/index.html` 由同一个模板生成，改模板后运行 `python showcase/build_showcase.py` 同步。

## 数据看板

建一张表，列：`date, channel, post_url, impressions, clicks, stars, downloads, issues, notes`。每次发完帖当天填，D14 和 D30 各做一次汇总。首屏转化率低于 3% 时优先换 GIF 和 CTA，不换定位。

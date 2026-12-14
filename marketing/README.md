# Humanizer Studio 推广包

按顺序读：

1. [positioning.md](positioning.md) — 受众、证据链、信息层级、关键词、渠道优先级。
2. [launch-copy.md](launch-copy.md) — GitHub Release、Product Hunt、Show HN、Reddit、X、LinkedIn、中文社区成稿。
3. [outreach.md](outreach.md) — 外联名单字段、首触/跟进模板、目录提交、跟踪指标。
4. [content-calendar.md](content-calendar.md) — 30 天排期、发布时段、每日检查。
5. [landing-copy.md](landing-copy.md) — SEO、Hero、卖点、对比表、FAQ、CTA。
6. [assets.md](assets.md) — 截图/GIF/视频规格，刷新命令，首屏检查。
7. [landing.html](landing.html) — 可直接发布的落地页，内嵌样式，引用 `showcase/preview.gif` 和 `og-card.png`。
8. [og-card.png](og-card.png) — 1200×630 社交预览图，由 [generate_og_card.py](generate_og_card.py) 生成。
9. [release-checklist.md](release-checklist.md) — 源码门禁、资源刷新、双平台构建、推送、Release、Pages、失败表。
10. [email-sequence.md](email-sequence.md) — 5 封邮件，D0/D3/D7/D14/D21，纯文本。
11. [objection-replies.md](objection-replies.md) — 12 条常见评论的中英文 paste-ready 回复。
12. [tracking.csv](tracking.csv) — 30 天渠道、素材、受众、链接、点击、下载、回复记录表。

## 第一周最短路径

1. 手动启用 GitHub Pages：Settings → Pages → Source → GitHub Actions。
2. 刷新 GIF 与站点：`python showcase/build_showcase.py && python showcase/build_preview.py`。
3. 按 [release-checklist.md](release-checklist.md) 过门禁、构建、推送、建 Release。正文用 `launch-copy.md` 的 GitHub Release 段。
4. D1 发 X 线程，D2 发 Product Hunt，D3 发 Show HN，D4–D5 分版块发 Reddit。
5. 每天把数据记进 [tracking.csv](tracking.csv)；评论按 [objection-replies.md](objection-replies.md) 回复。

## 固定话术

`本地改写 + 拟真击键回放。零依赖、无账号、无 API Key。`

`risk 50.0 → 10.4 · perplexity 0.75 → 1.00 · burstiness 0.16 → 0.75 · 98 tests / ~0.5s`

`不是同义词替换：多候选评分、受保护片段按字节还原、逐键可查的回放脚本。`

# Comment and objection replies

Paste-ready. Keep the flat tone. Never promise a detector result. If a reply is longer than six lines, cut it.

---

## 1. "这是不是骗过 AI 检测器？"

**EN:** It is a local rewrite plus a replay script. The four numbers are proxy signals for comparing drafts, not a detector score and not a guarantee. The mechanism is readable in the source and in `--dry-run`.

**ZH:** 本地改写 + 可检查的回放脚本。四个数字是草稿对比用的代理值，不是检测器分数，也没有保证。机制在源码和 `--dry-run` 里都能逐行看。

---

## 2. "这不就是同义词替换？"

**EN:** No. It generates several candidates, scores them on four writing signals, masks code/links/Markdown/HTML before rewriting, and restores those spans byte-for-byte. A fixed seed reproduces the result.

**ZH:** 不是。它生成多个候选，用四项写作信号打分，改写前遮罩代码、链接、Markdown 和 HTML，结束后按字节还原。seed 固定就能复现。

---

## 3. "为什么不直接用 ChatGPT 改？"

**EN:** You can. This tool does not call a model by default. The point is local, deterministic rewriting with protected spans, plus a keystroke timeline you can edit before recording.

**ZH:** 当然可以。这个工具默认不调用任何模型。差别在本地、可复现、保护片段，以及录屏前能逐键编辑的时间线。

---

## 4. "文本会上传到哪里？"

**EN:** Nowhere in the default path. Rewrite and replay run locally. Network is only used when you explicitly enable an LLM backend or OBS WebSocket.

**ZH:** 默认路径不上传。改写和回放都在本地。只有显式开启 LLM 后端或 OBS WebSocket 时才联网。

---

## 5. "检测器本来就不可靠，这些数字有什么意义？"

**EN:** Agreed. That is exactly why the README calls them proxy values. They are useful for comparing two drafts from the same tool, not for predicting any external system.

**ZH:** 同意。所以文档里明确叫代理值。它用来比较同一工具下的两版草稿，不预测任何外部系统。

---

## 6. "Windows 被 SmartScreen 拦了。"

**EN:** The EXE is unsigned, so SmartScreen warns on first run. Build from source with the included `.spec`, or use Windows Defender's "More info → Run anyway". Signing needs a certificate; it is on the list but not in 0.6.0.

**ZH:** EXE 未签名，首次运行会触发 SmartScreen。可以用仓库里的 `.spec` 从源码构建，或点「更多信息 → 仍要运行」。签名需要证书，0.6.0 还没做。

---

## 7. "macOS 打不开 / 提示已损坏。"

**EN:** The bundle is unsigned and quarantined. Run `xattr -dr com.apple.quarantine "Humanizer Studio.app"`, then approve it in System Settings → Privacy & Security. Replay also needs Accessibility and Automation permissions.

**ZH:** 程序包未签名且被隔离。执行 `xattr -dr com.apple.quarantine "Humanizer Studio.app"`，再到「系统设置 → 隐私与安全性」放行。回放还需要辅助功能和自动化权限。

---

## 8. "回放会不会真的打字？会不会停不下来？"

**EN:** Preview timeline and `--dry-run` send nothing. Start replay types into the focused window on a worker thread; Stop interrupts between keys. The compiled script lists every key and delay before you run it.

**ZH:** Preview timeline 和 `--dry-run` 不发任何按键。Start replay 在工作线程向焦点窗口发送真实按键，Stop 在按键间隙中断。脚本在回放前列出每次按键和延迟。

---

## 9. "只支持英文？"

**EN:** Local rewriting targets template-shaped English. Non-English text mostly passes through unchanged unless it hits a contraction or template rule. Replay handles non-ASCII via clipboard paste.

**ZH:** 本地改写针对模板化英文。非英文文本基本原样通过，除非命中收缩或模板规则。回放对非 ASCII 字符走剪贴板粘贴。

---

## 10. "65 个测试太少了吧。"

**EN:** They are targeted and deterministic: rewrite rules, masked-span restoration, timeline compilation, platform paths, and GUI wiring. Full suite runs in 0.38s with no network. More tests are welcome as PRs with a failing input.

**ZH:** 65 个是有针对性的确定性用例：改写规则、片段还原、时间线编译、平台路径和 GUI 接线。全套 0.38 秒、无网络。欢迎带失败输入提 PR 补测试。

---

## 11. "有没有 GitHub Pages 演示？"

**EN:** Yes, once the repo owner sets Settings → Pages → Source to GitHub Actions. The workflow deploys `docs/`. Until then the URL returns 404; the token cannot toggle that setting.

**ZH:** 有，但需要仓库所有者在 Settings → Pages → Source 选 GitHub Actions。workflow 会部署 `docs/`。在那之前链接是 404，token 改不了这个开关。

---

## 12. "许可证？"

**EN:** MIT. `LICENSE` is in the repo and in both release zips.

**ZH:** MIT。仓库和两个 release zip 里都有 `LICENSE`。

---

## Escalation rule

If a comment turns into a bug report, reply once with the issue template fields: input, seed, output, expected, version/OS. Move the thread to GitHub Issues on the second reply. Do not argue in threads.

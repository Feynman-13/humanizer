# Email sequence — 0.6.1

Five touches. Send from a personal address, not a no-reply mailbox. Replace `{{name}}`, `{{repo_url}}`, `{{download_url}}`. Plain text only; no tracking pixels.

---

## 1. D0 — launch

**Subject (EN):** Humanizer Studio 0.6.1 — local rewrite + keystroke replay

**Subject (ZH):** Humanizer Studio 0.6.1：本地改写 + 拟真击键回放
**Preview:** No upload, no API key, one window for both jobs.

```
{{name}},

Shipped 0.6.1 today. It does two things locally:

1. Rewrite template-shaped English with multiple candidates and four writing signals. Code, links, Markdown and HTML tags are masked before rewriting and restored byte-for-byte.
2. Replay the result as real keystrokes — pauses by clause/sentence/paragraph, log-normal jitter, and occasional type-then-correct sequences.

Desktop build: one window for rewrite and replay. Windows EXE and macOS .app are on the release page.

Numbers from the bundled sample, not a promise:
risk 50.0 -> 10.4 | perplexity 0.75 -> 1.00 | burstiness 0.16 -> 0.75 | 98 tests in ~0.5s

{{download_url}}
Source/docs: {{repo_url}}

Reply with the sentence that annoys you most in AI text. I read every answer.

— Feynman
Unsubscribe: {{unsubscribe_url}}
```

**CTA:** download  
**Metric:** click-through, reply rate.

---

## 2. D3 — proof

**Subject (EN):** What the four numbers actually measure  
**Subject (ZH):** 那四个数字到底在量什么  
**Preview:** They compare drafts. They do not predict a detector.

```
{{name}},

A clarification after Monday's email.

"risk", "perplexity", "burstiness" and the test count are proxy signals used to compare one draft against another. They are not a detector score and there is no guarantee attached.

What is deterministic: a fixed seed reproduces the same rewrite, and `--dry-run` prints every key and every delay in the replay script. You can read it before a single character is typed.

If you want to see the mechanism rather than the claim:
{{repo_url}}#how-it-works

The demo GIF at the top of the showcase page plays ~7.6s (960x420, 84 frames); the underlying replay timeline is 19.7s. It is a real replay, not a sped-up paste.

— Feynman
Unsubscribe: {{unsubscribe_url}}
```

**CTA:** showcase / source  
**Metric:** site visits, replies asking about method.

---

## 3. D7 — use case

**Subject (EN):** The replay is for screen recordings, not just text  
**Subject (ZH):** 回放不只是打字，是给录屏用的  
**Preview:** Compile once, inspect every key, then record.

```
{{name}},

One workflow people keep using:

Write the passage in the Rewrite tab. Send it to Replay. Click Analyze/compile. The timeline shows orange pauses, blue typing runs, purple mouse activity, green OBS controls. Double-click a row to change hesitation and recompile. Preview sends nothing. Start replay types into the focused Word window.

For OBS, enable WebSocket v5 and the desktop app will start/stop recording around the typing. No cloud service in the loop.

CLI equivalent:
  python -m humanizer.replay --dry-run essay.txt

Desktop guide: {{repo_url}}/blob/main/docs/desktop.md

If you record tutorials, this is the part worth trying first.

— Feynman
Unsubscribe: {{unsubscribe_url}}
```

**CTA:** desktop guide  
**Metric:** downloads attributed to this email.

---

## 4. D14 — roundup

**Subject (EN):** What changed in week one  
**Subject (ZH):** 第一周的反馈和改动  
**Preview:** Three fixes, two docs, one unresolved macOS question.

```
{{name}},

Week one, compressed:

- Fixed: loading a saved script now restores its speed and OBS settings.
- Fixed: `--from-script --speed` rescales the saved timeline; `--from-script --obs` adds recording controls when missing.
- Fixed: macOS clipboard path and AppleScript escaping in the platform layer.
- Added: Windows single-file EXE and macOS .app build scripts.
- Open: macOS notarization. The bundle is unsigned; the README has the one-line quarantine removal.

Nothing shipped behind a login. No telemetry.

Changelog and known limits: {{repo_url}}/blob/main/docs/desktop.md

Send me a broken sentence. That is how the rewrite rules get better.

— Feynman
Unsubscribe: {{unsubscribe_url}}
```

**CTA:** changelog  
**Metric:** replies, issue reports.

---

## 5. D21 — last call

**Subject (EN):** Last note from this launch  
**Subject (ZH):** 这次发布最后一封  
**Preview:** If it is not useful, ignore it. The repo stays up.

```
{{name}},

Last email in this sequence.

If Humanizer Studio is not useful to you, nothing else will arrive. The repo stays public and MIT-licensed.

If it is useful, the highest-value action is a concrete bug report: the input sentence, the seed, the output, and what felt wrong. That beats a star.

{{repo_url}}/issues
{{download_url}}

Thanks for reading this far.

— Feynman
Unsubscribe: {{unsubscribe_url}}
```

**CTA:** issues  
**Metric:** issue quality, final click-through.

---

## Sending rules

- One email per address per touch. Do not combine D0 and D3 if someone joins late; start them at the next scheduled touch.
- Keep the four numbers verbatim in every email that uses them.
- Never claim detector evasion. The words are "proxy signals", "compare drafts", "no guarantee".
- Plain text. No images, no tracking pixels, no URL shorteners.
- Record sends and results in `marketing/tracking.csv` on the D-row matching the email number.

# 0.6.1 release checklist

Order matters. Verify each gate before moving to the next.

## 1. Source gate

```bash
cd D:\做梦\ai-humanizer
python -m pip install -e ".[desktop]"
python -m unittest discover -s tests -v
python -m compileall -q humanizer tests
git status --short
```

Expected: `98 tests`, `OK`, no compile errors. No untracked probe files in repo root.

## 2. Refresh generated assets

```bash
python showcase/build_showcase.py
python showcase/build_preview.py
python marketing/generate_og_card.py
```

Expected: `showcase/index.html`, `docs/index.html`, `showcase/preview.gif` (960x420, 84 frames, ~7.56 s playback), `marketing/og-card.png` (1200x630). The 19.7 s figure in the showcase is the source replay timeline, not GIF playback. Check the GIF is not blank: `python -c "from PIL import Image; im=Image.open('showcase/preview.gif'); d=[im.seek(i) or im.info.get('duration',0) for i in range(im.n_frames)]; print(im.size, im.n_frames, sum(d)/1000)"` → `(960, 420) 84 7.56`.

## 3. Build Windows artifact

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/build_windows.ps1 -Python <bundled-python>
```

Expected: `dist\Humanizer Studio.exe` (~20.5 MB) and `dist\Humanizer-Studio-Windows.zip` (~20.2 MB). Check:

```powershell
Add-Type -AssemblyName System.Drawing
$exe = Resolve-Path 'dist\Humanizer Studio.exe'
& $exe --version
$zip = Resolve-Path 'dist\Humanizer-Studio-Windows.zip'
[System.IO.Compression.ZipFile]::OpenRead($zip).Entries | Select-Object FullName, Length
Get-FileHash $zip -Algorithm SHA256
```

Expected version line `Humanizer Studio.exe 0.6.1`; zip contains `Humanizer Studio.exe`, `README.md`, `LICENSE`.

## 4. Build macOS artifact

On a macOS host only:

```bash
bash scripts/build_macos.sh
# or, for both architectures:
UNIVERSAL=1 bash scripts/build_macos.sh
```

Expected: `dist/Humanizer Studio.app` and `dist/Humanizer-Studio-macOS.zip`. Local Windows cannot produce or notarize a macOS bundle. CI workflow `desktop-release.yml` builds both architectures on `desktop-v*` tags (macos-13 → `Humanizer-Studio-macOS-Intel.zip`, macos-14 → `Humanizer-Studio-macOS-AppleSilicon.zip`, each attached to the Release); local build requires macOS + Xcode command line tools. `UNIVERSAL=1` needs a universal2 Python.

## 5. Commit and push

```bash
git add -A
git commit -m "feat: expand marketing kit and launch assets"
```

If `git push origin main` fails with `Recv failure: Connection was reset`, use the API fallback:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\做梦\push_desktop.ps1
```

The script reads the credential via `git credential fill`, uploads changed blobs from HEAD diff, creates a commit on the remote base tree, and updates `refs/heads/main`. Verify with `Invoke-RestMethod` on `https://api.github.com/repos/Feynman-13/humanizer/commits/main` — the SHA must match the one printed by the script. Note: local HEAD and remote main may differ in commit SHA but not content; do not force-reset over HTTPS.

## 6. GitHub Release

1. Create tag `desktop-v0.6.1` pointing at the remote SHA above.
2. Title: `Humanizer Studio 0.6.1`.
3. Body: use `marketing/launch-copy.md` section 1 verbatim.
4. Attach `Humanizer-Studio-Windows.zip`, `Humanizer-Studio-macOS-Intel.zip`, and `Humanizer-Studio-macOS-AppleSilicon.zip` (CI uploads these names).
5. Attach SHA256 hashes as plain text in the body; generate with `Get-FileHash` (Windows) / `shasum -a 256` (macOS).

## 7. Pages

1. Settings → Pages → Source → **GitHub Actions**. This cannot be done through the API token; it needs a human click on the repo page.
2. The workflow `.github/workflows/pages.yml` deploys `docs/` on every push to `main`.
3. Verify `https://feynman-13.github.io/humanizer/showcase/` returns 200, not the 404 page.

## 8. Distribution

- X thread: `launch-copy.md` #5; pin the tweet with `showcase/preview.gif`.
- Product Hunt: `launch-copy.md` #2; attach `marketing/og-card.png`.
- Show HN: `launch-copy.md` #3; link to the landing page, not the repo.
- Reddit: `launch-copy.md` #4, per-subreddit variants; no link in title.
- Chinese channels: `launch-copy.md` #7 and the 3-minute script in `marketing/assets.md`.
- Email: `marketing/email-sequence.md`, D0/D3/D7/D14/D21.

## 9. Daily operation

Fill `marketing/tracking.csv` every day at the same hour. Use `marketing/objection-replies.md` for comments; never paste an unreviewed reply. At D27, run the retro row and decide the next 30 days.

## Failure table

| Failure | Cause | Fix |
| --- | --- | --- |
| `ImportError: attempted relative import with no known parent package` | spec pointed at `humanizer/app.py` | Use `packaging/entry.py` as Analysis input |
| `PermissionError: [WinError 5]` on EXE | stale GUI processes hold the file | Kill `Humanizer Studio` processes, rebuild |
| `git push` connection reset | HTTPS egress blocked | `push_desktop.ps1` API fallback |
| Pages 404 | source not set to GitHub Actions | Manual Settings → Pages toggle |
| macOS build "not open" | quarantine + unsigned bundle | `xattr -dr com.apple.quarantine "Humanizer Studio.app"`; approve in System Settings |
| GUI frozen on load | work on UI thread | Already fixed: analysis/compile/OBS in threads; verify version 0.6.1 |

# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller target for Humanizer Studio (Windows onefile / macOS app bundle)."""

import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
ICONS = ROOT / "packaging"


def _module_name(path: Path) -> str:
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


hidden = [_module_name(p) for p in (ROOT / "humanizer").rglob("*.py")]
hidden += [
    "pyautogui",
    "pyperclip",
    "websocket",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageFont",
]

datas = [
    (str(ROOT / "README.md"), "."),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "examples" / "sample_input.txt"), "examples"),
    (str(ROOT / "examples" / "replay_demo.txt"), "examples"),
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["numpy", "pandas", "matplotlib", "scipy", "pytest", "tkinter.test"],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data)

if sys.platform == "darwin":
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="Humanizer Studio",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        icon=str(ICONS / "humanizer.icns"),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=False,
        name="Humanizer Studio",
    )
    app = BUNDLE(
        coll,
        name="Humanizer Studio.app",
        icon=str(ICONS / "humanizer.icns"),
        bundle_identifier="com.feynman13.humanizer",
        info_plist={
            "CFBundleName": "Humanizer Studio",
            "CFBundleDisplayName": "Humanizer Studio",
            "NSHighResolutionCapable": True,
            "NSAppleEventsUsageDescription": (
                "Humanizer Studio sends keystrokes to the window you choose for replay."
            ),
            "LSMinimumSystemVersion": "11.0",
        },
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="Humanizer Studio",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        icon=str(ICONS / "humanizer.ico"),
    )

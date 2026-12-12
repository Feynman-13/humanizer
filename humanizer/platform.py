"""Platform-specific glue for the desktop build.

Kept in one small module so the rewrite engine, replay driver and GUI never
branch on ``sys.platform`` inline. Nothing here imports Tk; it is safe to use
from the CLI, tests and the packaged app.
"""

from __future__ import annotations

import subprocess
import sys

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"

FONT_UI = "Segoe UI" if IS_WINDOWS else ("SF Pro Text" if IS_MACOS else "DejaVu Sans")
FONT_MONO = "Consolas" if IS_WINDOWS else ("Menlo" if IS_MACOS else "DejaVu Sans Mono")
MODIFIER_LABEL = "⌘" if IS_MACOS else "Ctrl"


def paste_keys() -> tuple[str, str]:
    """Shortcut used to paste non-ASCII characters into the focused window."""
    return ("command", "v") if IS_MACOS else ("ctrl", "v")


def focus_window(title_part: str) -> bool:
    """Raise a window whose title contains *title_part*.

    Windows uses the Win32 API. macOS uses System Events through ``osascript``,
    which is why the packaged app needs Automation permission on first run.
    Other platforms return False and the caller falls back to manual focus.
    """
    if not title_part:
        return False
    if IS_WINDOWS:
        return _focus_windows(title_part)
    if IS_MACOS:
        return _focus_macos(title_part)
    return False


def _focus_windows(title_part: str) -> bool:
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        matches: list[int] = []
        proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def collect(hwnd: int, _: int) -> bool:
            length = user32.GetWindowTextLengthW(hwnd)
            if length:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if title_part.casefold() in buf.value.casefold():
                    matches.append(hwnd)
            return True

        user32.EnumWindows(proc_type(collect), 0)
        if not matches:
            return False
        user32.ShowWindow(matches[0], 9)  # SW_RESTORE
        user32.SetForegroundWindow(matches[0])
        return True
    except Exception:
        return False


def _focus_macos(title_part: str) -> bool:
    # Escape the two characters AppleScript treats specially in a literal.
    needle = title_part.replace("\\", "\\\\").replace('"', '\\"')
    script = (
        'tell application "System Events"\n'
        "  repeat with p in (every process whose visible is true)\n"
        "    repeat with w in (windows of p)\n"
        f'      if (name of w) contains "{needle}" then\n'
        "        set frontmost of p to true\n"
        '        perform action "AXRaise" of w\n'
        "        return true\n"
        "      end if\n"
        "    end repeat\n"
        "  end repeat\n"
        "end tell\n"
        "return false\n"
    )
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and result.stdout.strip() == b"true"

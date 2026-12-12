"""Render an animated GIF preview of the replay timeline for the repo README.

The frames are drawn from the same compiled script that drives the interactive
showcase, so the typed text, pauses and corrections match the HTML demo.

Run from the repository root:
    python showcase/build_preview.py
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 960, 420
FRAMES = 84
FRAME_MS = 95

BG = (7, 11, 20)
GRID = (19, 28, 44)
PANEL = (17, 24, 40)
LINE = (38, 50, 70)
TEXT = (232, 237, 247)
MUTED = (147, 162, 187)
PAPER = (248, 249, 252)
INK = (31, 41, 55)
ACCENT = (94, 234, 212)
ROSE = (251, 113, 133)
KIND_COLOR = {
    "pause": (251, 191, 36),
    "type": (96, 165, 250),
    "activity": (167, 139, 250),
    "control": (52, 211, 153),
}
KIND_LABEL = {
    "pause": "THINK",
    "type": "TYPE",
    "activity": "ACTIVITY",
    "control": "OBS",
}


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    aliases = {
        "arial.ttf": "DejaVuSans.ttf",
        "arialbd.ttf": "DejaVuSans-Bold.ttf",
    }
    names = [name, aliases.get(name, name)]
    candidates = [
        root / candidate
        for root in (
            Path("C:/Windows/Fonts"),
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts"),
            Path("/usr/share/fonts/truetype/msttcorefonts"),
            Path("/usr/share/fonts/truetype/dejavu"),
        )
        for candidate in names
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


FONT_SMALL = load_font("arial.ttf", 12)
FONT_LABEL = load_font("arialbd.ttf", 13)
FONT_BODY = load_font("arial.ttf", 17)
FONT_TITLE = load_font("arialbd.ttf", 20)
FONT_STAT = load_font("arialbd.ttf", 15)


def wrap(text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split(" "):
        candidate = word if not current else current + " " + word
        if font.getlength(candidate) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def build_states(data: dict) -> tuple[list[dict], int]:
    events: list[tuple[int, object]] = []
    cursor = 0
    for action in data["actions"]:
        events.append((cursor, ("start", action)))
        end = cursor
        if action["kind"] == "type":
            for key, delay in action["strokes"]:
                end += delay
                events.append((end, ("char", key)))
        else:
            end += action.get("pause") or 0
        cursor = end
    total = max(cursor, 1)

    states: list[dict] = []
    buffer = ""
    typed = 0
    corrections = 0
    label = "waiting for replay"
    kind = "type"
    flash_until = -1.0
    index = 0

    for frame in range(FRAMES):
        now = total * frame / (FRAMES - 1)
        while index < len(events) and events[index][0] <= now:
            _, payload = events[index]
            if payload[0] == "char":
                key = payload[1]
                if key == "\b":
                    buffer = buffer[:-1]
                    corrections += 1
                    flash_until = now + 320
                else:
                    buffer += key
                    typed += 1
            else:
                action = payload[1]
                label = action["label"]
                kind = action["kind"]
            index += 1
        states.append(
            {
                "now": now,
                "buffer": buffer,
                "typed": typed,
                "corrections": corrections,
                "label": label,
                "kind": kind,
                "flash": now < flash_until,
            }
        )
    return states, total


def draw_frame(state: dict, segments: list[tuple[int, int, str]], total: int) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)

    for x in range(0, WIDTH, 40):
        draw.line((x, 0, x, HEIGHT), fill=GRID, width=1)
    for y in range(0, HEIGHT, 40):
        draw.line((0, y, WIDTH, y), fill=GRID, width=1)

    draw.text((40, 22), "AI HUMANIZER", font=FONT_TITLE, fill=ACCENT)
    draw.text((204, 29), "WRITING REPLAY · REAL TIMELINE", font=FONT_SMALL, fill=MUTED)
    draw.text((792, 29), "SEED 7  ·  LIVE", font=FONT_SMALL, fill=(52, 211, 153))

    # Document window.
    draw.rounded_rectangle((40, 66, 604, 322), radius=16, fill=PAPER,
                           outline=ROSE if state["flash"] else LINE, width=3 if state["flash"] else 1)
    draw.text((62, 84), "SIMULATED WORD WINDOW", font=FONT_LABEL, fill=(132, 145, 163))
    y = 116
    lines = wrap(state["buffer"], FONT_BODY, 510) or [""]
    for line in lines:
        draw.text((64, y), line, font=FONT_BODY, fill=INK)
        y += 27
    caret_x = 64 + int(FONT_BODY.getlength(lines[-1]))
    draw.rectangle((caret_x, y - 27, caret_x + 2, y - 5), fill=INK)

    # Telemetry panel.
    draw.rounded_rectangle((626, 66, 920, 322), radius=16, fill=PANEL, outline=LINE, width=1)
    draw.text((648, 86), "CURRENT BEAT", font=FONT_LABEL, fill=MUTED)
    color = KIND_COLOR.get(state["kind"], KIND_COLOR["type"])
    draw.rounded_rectangle((648, 110, 648 + 74, 136), radius=9, fill=color)
    draw.text((658, 115), KIND_LABEL.get(state["kind"], "TYPE"), font=FONT_LABEL, fill=(7, 11, 20))
    y = 150
    for line in wrap(state["label"], FONT_BODY, 250)[:3]:
        draw.text((648, y), line, font=FONT_BODY, fill=TEXT)
        y += 24
    draw.text((648, 246), f"{state['now'] / 1000:5.1f}s elapsed", font=FONT_STAT, fill=ACCENT)
    draw.text((648, 276), f"{state['typed']} keys  ·  {state['corrections']} corrections", font=FONT_SMALL, fill=MUTED)

    # Timeline.
    draw.text((40, 338), "EVENT TIMELINE", font=FONT_LABEL, fill=MUTED)
    draw.rounded_rectangle((40, 362, 920, 392), radius=7, fill=(3, 7, 15), outline=LINE, width=1)
    for start, end, kind in segments:
        x1 = 40 + int(start / total * 880)
        x2 = x1 + max(3, int((end - start) / total * 880))
        draw.rectangle((x1, 363, min(920, x2), 391), fill=KIND_COLOR.get(kind, KIND_COLOR["type"]))
    play_x = 40 + int(state["now"] / total * 880)
    draw.line((play_x, 358, play_x, 396), fill=(255, 255, 255), width=3)
    draw.ellipse((play_x - 5, 354, play_x + 5, 364), fill=(255, 255, 255))

    draw.text((40, 400), "pause · keystroke · activity · OBS control", font=FONT_SMALL, fill=MUTED)
    return image


def main() -> None:
    data = json.loads((HERE / "demo-script.json").read_text(encoding="utf-8"))
    states, total = build_states(data)

    segments: list[tuple[int, int, str]] = []
    cursor = 0
    for action in data["actions"]:
        end = cursor
        if action["kind"] == "type":
            end += sum(delay for _, delay in action["strokes"])
        else:
            end += action.get("pause") or 0
        segments.append((cursor, end, action["kind"]))
        cursor = end

    frames = [draw_frame(state, segments, total) for state in states]
    output = HERE / "preview.gif"
    frames[0].save(
        output,
        save_all=True,
        append_images=frames[1:],
        duration=FRAME_MS,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"wrote {output}: {len(frames)} frames, {total / 1000:.1f}s source timeline")


if __name__ == "__main__":
    main()

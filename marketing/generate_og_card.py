"""Generate the 1200x630 Open Graph card for the landing page and social posts."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "og-card.png"

W, H = 1200, 630
BG = (7, 11, 20, 255)
PANEL = (17, 24, 40, 255)
ACCENT = (94, 234, 212, 255)
BLUE = (96, 165, 250, 255)
ROSE = (251, 113, 133, 255)
TEXT = (232, 237, 247, 255)
MUTED = (148, 163, 184, 255)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = []
    if bold:
        candidates += [
            Path("C:/Windows/Fonts/arialbd.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ]
    else:
        candidates += [
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def main() -> None:
    image = Image.new("RGBA", (W, H), BG)
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((40, 40, W - 40, H - 40), radius=36, fill=PANEL, outline=ACCENT, width=3)
    draw.text((80, 92), "HUMANIZER STUDIO", font=font(30, bold=True), fill=ACCENT)
    draw.text((80, 154), "Make AI text sound human.", font=font(62, bold=True), fill=TEXT)
    draw.text((80, 236), "Local rewrite + real keystroke replay.", font=font(34), fill=MUTED)

    metrics = [
        ("risk", "50.0 -> 10.4"),
        ("perplexity", "0.75 -> 1.00"),
        ("burstiness", "0.16 -> 0.75"),
    ]
    x = 80
    for label, value in metrics:
        draw.rounded_rectangle((x, 320, x + 320, 428), radius=18, fill=(11, 17, 30, 255))
        draw.text((x + 22, 338), label, font=font(20), fill=MUTED)
        draw.text((x + 22, 372), value, font=font(28, bold=True), fill=TEXT)
        x += 344

    draw.text((80, 470), "Zero dependencies   /   No API key    /    98 tests in ~0.5s", font=font(26), fill=MUTED)
    draw.text((80, 522), "github.com/Feynman-13/humanizer", font=font(26, bold=True), fill=ACCENT)

    draw.rounded_rectangle((80, 576, 1120, 588), radius=6, fill=(38, 50, 70, 255))
    for x0, color in ((96, BLUE), (280, ROSE), (470, ACCENT), (690, BLUE), (900, ROSE)):
        draw.rounded_rectangle((x0, 568, x0 + 120, 596), radius=10, fill=color)

    image.convert("RGB").save(OUT, quality=95)
    print(f"wrote {OUT} ({W}x{H})")


if __name__ == "__main__":
    main()

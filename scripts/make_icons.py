"""Generate the desktop app icons from one 512px master."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "packaging"
OUT.mkdir(exist_ok=True)

SIZE = 512
BG = (7, 11, 20, 255)
PANEL = (17, 24, 40, 255)
ACCENT = (94, 234, 212, 255)
BLUE = (96, 165, 250, 255)
ROSE = (251, 113, 133, 255)


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ):
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def master() -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((16, 16, SIZE - 16, SIZE - 16), radius=96, fill=BG, outline=ACCENT, width=8)
    draw.rounded_rectangle((64, 64, SIZE - 64, SIZE - 64), radius=64, fill=PANEL)

    font = load_font(268)
    text = "H"
    box = draw.textbbox((0, 0), text, font=font)
    x = (SIZE - (box[2] - box[0])) / 2 - box[0]
    y = (SIZE - (box[3] - box[1])) / 2 - box[1] - 18
    draw.text((x, y), text, font=font, fill=ACCENT)

    draw.rounded_rectangle((128, 396, 384, 408), radius=6, fill=(38, 50, 70, 255))
    for x0, color in ((150, BLUE), (214, ROSE), (278, ACCENT), (342, BLUE)):
        draw.rounded_rectangle((x0, 390, x0 + 34, 414), radius=8, fill=color)
    return image


def main() -> None:
    image = master()
    ico = OUT / "humanizer.ico"
    icns = OUT / "humanizer.icns"
    image.save(ico, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    image.save(icns, sizes=[16, 32, 64, 128, 256, 512])
    print(f"wrote {ico} and {icns}")


if __name__ == "__main__":
    main()

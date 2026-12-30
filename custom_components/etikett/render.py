"""Etiketten als Bild erzeugen."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .const import DOTS_PER_MM, MAX_LENGTH_MM, PRINT_DOTS

FONT = Path(__file__).parent / "fonts" / "DejaVuSans-Bold.ttf"
MARGIN = DOTS_PER_MM
MIN_FONT, MAX_FONT = 10, 72


def render_text(text: str, length_mm: int | None = None) -> Image.Image:
    """Zeichne Text so groß wie möglich. Ohne Länge passt sich das Etikett an."""
    text = "\n".join(line.strip() for line in text.strip().splitlines())
    if not text:
        raise ValueError("Der Text ist leer")
    max_width = (length_mm or MAX_LENGTH_MM) * DOTS_PER_MM - 2 * MARGIN
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    for size in range(MAX_FONT, MIN_FONT - 1, -1):
        font = ImageFont.truetype(str(FONT), size)
        left, top, right, bottom = probe.multiline_textbbox(
            (0, 0), text, font=font, align="center", spacing=2
        )
        if right - left <= max_width and bottom - top <= PRINT_DOTS - 4:
            break
    else:
        raise ValueError("Der Text passt nicht auf das Etikett")
    text_width = int(right - left + 0.999)
    width = length_mm * DOTS_PER_MM if length_mm else text_width + 2 * MARGIN
    image = Image.new("L", (width, PRINT_DOTS), 255)
    ImageDraw.Draw(image).multiline_text(
        ((width - text_width) // 2 - left, (PRINT_DOTS - (bottom - top)) // 2 - top),
        text,
        font=font,
        fill=0,
        align="center",
        spacing=2,
    )
    return image.point(lambda p: 0 if p < 128 else 255)


def to_png(image: Image.Image) -> bytes:
    """Gib das Bild als PNG zurück."""
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()

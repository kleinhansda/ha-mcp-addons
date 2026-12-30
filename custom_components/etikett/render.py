"""Etiketten als Bild erzeugen."""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

import segno
from PIL import Image, ImageDraw, ImageFont

from .const import (
    DEFAULT_FONT,
    DOTS_PER_MM,
    FALLBACK_FONT,
    FONTS,
    MAX_LENGTH_MM,
    PRINT_DOTS,
)

FONT_DIR = Path(__file__).parent / "fonts"
MARGIN = DOTS_PER_MM
MIN_FONT, MAX_FONT = 10, 110
SPACING = 2


@lru_cache(maxsize=256)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FONTS[name]), size)


@lru_cache(maxsize=1024)
def _has_glyph(name: str, char: str) -> bool:
    font = _font(name, 40)
    missing = font.getmask("\uffff")
    glyph = font.getmask(char)
    return glyph.size != missing.size or bytes(glyph) != bytes(missing)


def pick_font(name: str, text: str) -> str:
    """Nimm die klassische Schrift, wenn der gewählten Schrift Zeichen fehlen."""
    if all(char.isspace() or _has_glyph(name, char) for char in text):
        return name
    return FALLBACK_FONT


def render_qr(content: str) -> Image.Image:
    """Zeichne einen QR-Code so groß, wie es die Bandhöhe zulässt."""
    try:
        code = segno.make_qr(content, error="l")
    except segno.DataOverflowError as err:
        raise ValueError("Der Inhalt ist zu lang für einen QR-Code") from err
    modules = [bytes(row) for row in code.matrix]
    scale = PRINT_DOTS // len(modules)
    if scale < 2:
        raise ValueError("Der Inhalt ist zu lang für einen lesbaren QR-Code")
    image = Image.new("L", (len(modules), len(modules)), 255)
    image.putdata([0 if module else 255 for row in modules for module in row])
    size = len(modules) * scale
    return image.resize((size, size), Image.Resampling.NEAREST)


def render_text(text: str, max_width: int, name: str = DEFAULT_FONT) -> Image.Image:
    """Zeichne Text so groß wie möglich, eng beschnitten."""
    if not _has_glyph(name, "→"):
        # Pfeil der Kabel-Vorlage, damit die gewählte Schrift erhalten bleibt
        text = text.replace("→", ">")
    name = pick_font(name, text)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    for size in range(MAX_FONT, MIN_FONT - 1, -1):
        font = _font(name, size)
        left, top, right, bottom = probe.multiline_textbbox(
            (0, 0), text, font=font, align="center", spacing=SPACING
        )
        if right - left <= max_width and bottom - top <= PRINT_DOTS - 4:
            break
    else:
        raise ValueError("Der Text passt nicht auf das Etikett")
    width, height = int(right - left + 0.999), int(bottom - top + 0.999)
    image = Image.new("L", (width, height), 255)
    ImageDraw.Draw(image).multiline_text(
        (-left, -top), text, font=font, fill=0, align="center", spacing=SPACING
    )
    return image


def render_label(
    text: str,
    qr: str | None = None,
    length_mm: int | None = None,
    font: str | None = None,
) -> Image.Image:
    """Setze QR-Code und Text zusammen. Ohne Länge passt sich das Etikett an."""
    text = "\n".join(line.strip() for line in text.strip().splitlines())
    qr = (qr or "").strip()
    if not text and not qr:
        raise ValueError("Das Etikett ist leer")
    space = (length_mm or MAX_LENGTH_MM) * DOTS_PER_MM - 2 * MARGIN
    parts = []
    if qr:
        parts.append(render_qr(qr))
        # Ruhezone, damit der Code lesbar bleibt
        space -= parts[0].width + 2 * MARGIN
    if text:
        if space < 1:
            raise ValueError("Der Text passt nicht auf das Etikett")
        parts.append(render_text(text, space, font or DEFAULT_FONT))
    elif space < -2 * MARGIN:
        raise ValueError("Der QR-Code passt nicht auf das Etikett")
    content = sum(part.width for part in parts) + 2 * MARGIN * (len(parts) - 1)
    width = length_mm * DOTS_PER_MM if length_mm else content + 2 * MARGIN
    image = Image.new("L", (width, PRINT_DOTS), 255)
    x = (width - content) // 2
    for part in parts:
        image.paste(part, (x, (PRINT_DOTS - part.height) // 2))
        x += part.width + 2 * MARGIN
    return image.point(lambda p: 0 if p < 128 else 255)


def to_png(image: Image.Image) -> bytes:
    """Gib das Bild als PNG zurück."""
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()

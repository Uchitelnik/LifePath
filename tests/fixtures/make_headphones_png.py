"""Generate a deterministic product-screenshot PNG fixture (pure stdlib).

Why: task 3.2 needs a live vision test ("upload a headphones screenshot for
$120 — the model names the product and the price"). Image-generation services
are not part of the allowed stack, so this script builds the fixture with
nothing but the Python standard library: a tiny 5x7 bitmap font is rendered
onto an RGB canvas and packed into a PNG (zlib + struct).

Run:
    .venv\\Scripts\\python.exe tests\\fixtures\\make_headphones_png.py

Output: tests/fixtures/headphones_screenshot.png
"""

import struct
import zlib
from pathlib import Path

# ---------------------------------------------------------------------------
# 5x7 bitmap font (subset: only the glyphs used by the fixture texts)
# ---------------------------------------------------------------------------

FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11111", "10001", "10001", "11111", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "$": ["00100", "01111", "10100", "01110", "00101", "11110", "00100"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01111"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}

# ---------------------------------------------------------------------------
# Tiny RGB canvas
# ---------------------------------------------------------------------------


class Canvas:
    def __init__(self, width: int, height: int, background=(255, 255, 255)):
        self.width = width
        self.height = height
        self.pixels = [[background] * width for _ in range(height)]

    def fill_rect(self, x: int, y: int, w: int, h: int, color) -> None:
        for row in range(y, min(y + h, self.height)):
            for col in range(x, min(x + w, self.width)):
                self.pixels[row][col] = color

    def draw_text(self, x: int, y: int, text: str, scale: int, color) -> int:
        """Draw text with the 5x7 font, `scale` px per font pixel.

        Returns the total width in pixels.
        """
        cursor = x
        for char in text.upper():
            glyph = FONT.get(char)
            if glyph is None:
                char = " "
                glyph = FONT[" "]
            for gy, row_bits in enumerate(glyph):
                for gx, bit in enumerate(row_bits):
                    if bit == "1":
                        self.fill_rect(
                            cursor + gx * scale,
                            y + gy * scale,
                            scale,
                            scale,
                            color,
                        )
            cursor += (len(glyph[0]) + 1) * scale  # 1-px letter spacing
        return cursor - x - scale

    def to_png_bytes(self) -> bytes:
        """Pack the canvas into a PNG (color type 2, 8-bit RGB)."""

        def chunk(tag: bytes, data: bytes) -> bytes:
            return (
                struct.pack(">I", len(data))
                + tag
                + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
            )

        raw = b"".join(
            b"\x00" + b"".join(struct.pack("BBB", *px) for px in row)
            for row in self.pixels
        )
        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b"")
        )


# ---------------------------------------------------------------------------
# Fixture layout: a simple online-store product page
# ---------------------------------------------------------------------------

DARK = (24, 24, 24)
GREY = (130, 130, 130)
BLUE = (37, 99, 235)
WHITE = (255, 255, 255)

canvas = Canvas(1000, 640)

# Title
canvas.draw_text(40, 40, "WIRELESS HEADPHONES", scale=8, color=DARK)

# Thin divider line
canvas.fill_rect(40, 140, 920, 3, (230, 230, 230))

# Price, big and clear
canvas.draw_text(40, 220, "$120.00", scale=16, color=DARK)

# "Add to cart" button with white text on blue
button_text = "ADD TO CART"
button_scale = 6
text_w = len(button_text) * 6 * button_scale - button_scale
canvas.fill_rect(40, 420, text_w + 60, 7 * button_scale + 44, BLUE)
canvas.draw_text(70, 442, button_text, scale=button_scale, color=WHITE)

# Small grey shipping note
canvas.draw_text(40, 560, "FREE SHIPPING", scale=4, color=GREY)

out_path = Path(__file__).with_name("headphones_screenshot.png")
out_path.write_bytes(canvas.to_png_bytes())
print(f"written: {out_path} ({out_path.stat().st_size // 1024} KB)")

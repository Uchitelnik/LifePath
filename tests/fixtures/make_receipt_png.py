"""Generate a simple receipt PNG fixture (pure stdlib) for the A3 test set.

Run:
    .venv\\Scripts\\python.exe tests\\fixtures\\make_receipt_png.py

Output: tests/fixtures/receipt_1.png
"""

import struct
import zlib
from pathlib import Path

FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "I": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11111", "10001", "10001", "11111", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "$": ["00100", "01111", "10100", "01110", "00101", "11110", "00100"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01111"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["10001", "10001", "10001", "11111", "00001", "00001", "00001"],
    "6": ["01111", "10000", "10000", "11110", "10001", "10001", "01110"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}

DARK = (24, 24, 24)


class Canvas:
    def __init__(self, width, height, background=(255, 255, 255)):
        self.width = width
        self.height = height
        self.pixels = [[background] * width for _ in range(height)]

    def draw_text(self, x, y, text, scale, color):
        cursor = x
        for char in text.upper():
            glyph = FONT.get(char, FONT[" "])
            for gy, row_bits in enumerate(glyph):
                for gx, bit in enumerate(row_bits):
                    if bit == "1":
                        for yy in range(y + gy * scale, y + (gy + 1) * scale):
                            for xx in range(cursor + gx * scale, cursor + (gx + 1) * scale):
                                if 0 <= xx < self.width and 0 <= yy < self.height:
                                    self.pixels[yy][xx] = color
            cursor += 6 * scale
        return cursor - x

    def to_png_bytes(self):
        def chunk(tag, data):
            return (
                struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
            )

        raw = b"".join(
            b"\x00" + b"".join(struct.pack("BBB", *px) for px in row)
            for row in self.pixels
        )
        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
        )


canvas = Canvas(560, 420)
canvas.draw_text(40, 30, "RECEIPT #1", scale=6, color=DARK)
# dashed divider
for x in range(40, 520, 12):
    canvas.draw_text(x, 95, ".", 2, (150, 150, 150))

canvas.draw_text(40, 130, "COFFEE 3 X $4", scale=5, color=DARK)
canvas.draw_text(40, 185, "SNACKS", scale=5, color=DARK)
canvas.draw_text(330, 185, "$6", scale=5, color=DARK)
canvas.draw_text(40, 250, "TOTAL", scale=7, color=DARK)
canvas.draw_text(300, 250, "$18", scale=7, color=DARK)
canvas.draw_text(40, 330, "THANK YOU", scale=4, color=(130, 130, 130))

out_path = Path(__file__).with_name("receipt_1.png")
out_path.write_bytes(canvas.to_png_bytes())
print(f"written: {out_path} ({out_path.stat().st_size // 1024} KB)")

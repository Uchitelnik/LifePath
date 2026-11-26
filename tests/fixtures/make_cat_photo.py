"""Generate a "cat photo" PNG fixture (pure stdlib) for Day 5 / task 5.2.

The judge check: upload an image WITHOUT any product or receipt — the site
must answer with a friendly "nothing found" hint and keep the open plan.
This file draws a pixel-art cat so the demo looks like the spec scenario.

Run:
    .venv\\Scripts\\python.exe tests\\fixtures\\make_cat_photo.py

Output: tests/fixtures/cat_photo.png
"""

import struct
import zlib
from pathlib import Path

# 16x16 pixel-art cat. '.' = white background, O = orange, D = dark, P = pink.
CAT_GRID = [
    "..OO........OO..",
    ".OOOO......OOOO.",
    ".OOOOOOOOOOOOOO.",
    "OOOOOOOOOOOOOOOO",
    "OOODDOOOOOOODDOO",
    "OOODDOOOOOOODDOO",
    "OOOOOOODDOOOOOOO",
    "OOOOOODOOODOOOOO",
    "OOOOOODOOODOOOOO",
    "OOOOOOOOOOOOOOOO",
    ".OOOOOOOOOOOOOO.",
    "..OOOOOOOOOOOO..",
    ".PPOOOOOOOOOOPP.",
    ".PPOOOOOOOOOOPP.",
    "..OOOOOOOOOOOO..",
    "...OOOOOOOOOO...",
]

COLORS = {
    ".": (255, 255, 255),  # white background
    "O": (230, 145, 56),   # orange fur
    "D": (40, 40, 40),     # eyes / nose / mouth
    "P": (244, 172, 168),  # pink paws
}

SCALE = 30  # 16 px art -> 480x480 image


def to_png_bytes(width: int, height: int, pixels: list[list[tuple]]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = b"".join(
        b"\x00" + b"".join(struct.pack("BBB", *px) for px in row) for row in pixels
    )
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


# Paint the scaled grid.
rows, cols = len(CAT_GRID), len(CAT_GRID[0])
pixels = [[COLORS["."]] * (cols * SCALE) for _ in range(rows * SCALE)]
for gy, line in enumerate(CAT_GRID):
    for gx, char in enumerate(line):
        color = COLORS[char]
        for y in range(gy * SCALE, (gy + 1) * SCALE):
            for x in range(gx * SCALE, (gx + 1) * SCALE):
                pixels[y][x] = color

out_path = Path(__file__).with_name("cat_photo.png")
out_path.write_bytes(to_png_bytes(cols * SCALE, rows * SCALE, pixels))
print(f"written: {out_path} ({out_path.stat().st_size // 1024} KB)")

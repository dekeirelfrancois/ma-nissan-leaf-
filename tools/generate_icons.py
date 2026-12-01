"""Génère les icônes PNG de la PWA (éclair sur fond vert arrondi) sans dépendance."""
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "app" / "static" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

BG = (42, 158, 82, 255)
BG_CORNER = (33, 126, 64, 255)
BOLT = (255, 255, 255, 255)
TRANSPARENT = (0, 0, 0, 0)

BOLT_POLYGON = [
    (0.58, 0.06), (0.28, 0.56), (0.47, 0.56),
    (0.38, 0.94), (0.72, 0.42), (0.52, 0.42), (0.66, 0.06),
]


def inside_bolt(x, y):
    px, py = x, y
    inside = False
    j = len(BOLT_POLYGON) - 1
    for i in range(len(BOLT_POLYGON)):
        xi, yi = BOLT_POLYGON[i]
        xj, yj = BOLT_POLYGON[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def rounded_alpha(x, y, size, radius):
    near_x = min(max(x, radius), size - 1 - radius)
    near_y = min(max(y, radius), size - 1 - radius)
    if (x - near_x) ** 2 + (y - near_y) ** 2 <= radius ** 2 or (near_x == x and near_y == y):
        return True
    return False


def make_icon(size, maskable=False):
    scale = size / 512.0
    radius = int(size * (0.0 if maskable else 0.22))
    margin = 0.0 if maskable else 0.10
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            if not maskable and not rounded_alpha(x, y, size, radius):
                row += struct.pack("4B", *TRANSPARENT)
                continue
            nx, ny = x / size, y / size
            color = BG if rounded_alpha(x, y, size, max(1, radius - 1)) else BG_CORNER
            bx, by = (nx - margin) / (1 - 2 * margin), (ny - margin) / (1 - 2 * margin)
            if 0 <= bx <= 1 and 0 <= by <= 1 and inside_bolt(bx, by):
                color = BOLT
            row += struct.pack("4B", *color)
        rows.append(bytes(row))
    return encode_png(size, size, rows)


def encode_png(width, height, rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    raw = b"".join(b"\x00" + row for row in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


for name, size, maskable in [
    ("icon-192.png", 192, False),
    ("icon-512.png", 512, False),
    ("icon-maskable-512.png", 512, True),
]:
    (OUT / name).write_bytes(make_icon(size, maskable))
    print("écrit", name)

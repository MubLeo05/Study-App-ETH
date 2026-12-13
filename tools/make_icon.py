"""Zeichnet das Polytracker-Logo und speichert es als PNG und ICO (nur Python-Standardbibliothek).

    python tools\\make_icon.py

Motiv: weisses «P» auf einem Verlauf von ETH-Blau zu ETH-Petrol. Der Bogen des P ist ein
Fortschrittsring: drei Viertel voll, das letzte Viertel halbtransparent («Tracker»).
"""
from __future__ import annotations

import math
import os
import struct
import zlib

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ASSETS = os.path.join(ROOT, "assets")

ETH_BLUE = (0x21, 0x5C, 0xAF)
ETH_PETROL = (0x00, 0x78, 0x94)

# Geometrie in Einheiten 0..1
RADIUS = 0.23          # Ecken des Hintergrunds
T = 0.115              # Strichstärke des P
STEM_X = 0.355
TOP_Y, BOT_Y = 0.255, 0.595
CX, CY = 0.515, (TOP_Y + BOT_Y) / 2
R = (BOT_Y - TOP_Y) / 2
STEM_BOTTOM = 0.765
SEMI = 0.42            # Deckkraft des «noch offenen» Viertels


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def in_round_rect(x, y):
    r = RADIUS
    qx = abs(x - 0.5) - (0.5 - r)
    qy = abs(y - 0.5) - (0.5 - r)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r
    return outside <= 0


def shape(x, y):
    """-> 0 (nichts), 1 (weiss), 2 (halbtransparent)"""
    h = T / 2
    # Stamm und obere Querlinie: voll
    if seg_dist(x, y, STEM_X, TOP_Y, STEM_X, STEM_BOTTOM) <= h:
        return 1
    if seg_dist(x, y, STEM_X, TOP_Y, CX, TOP_Y) <= h:
        return 1
    # Bogen rechts: oben -> rechts voll, rechts -> unten halbtransparent
    d = math.hypot(x - CX, y - CY)
    if abs(d - R) <= h and x >= CX:
        ang = math.degrees(math.atan2(CY - y, x - CX))  # +90 = oben, -90 = unten
        return 1 if ang >= 0 else 2
    if seg_dist(x, y, STEM_X, BOT_Y, CX, BOT_Y) <= h:
        return 2
    return 0


def render(size: int, ss: int = 4) -> bytes:
    rows = []
    for py in range(size):
        row = bytearray()
        for px_ in range(size):
            bg = white = semi = 0
            for sy in range(ss):
                for sx in range(ss):
                    x = (px_ + (sx + 0.5) / ss) / size
                    y = (py + (sy + 0.5) / ss) / size
                    if not in_round_rect(x, y):
                        continue
                    bg += 1
                    s = shape(x, y)
                    if s == 1:
                        white += 1
                    elif s == 2:
                        semi += 1
            n = ss * ss
            # Verlauf diagonal von ETH-Blau (oben links) zu ETH-Petrol (unten rechts)
            g = min(1.0, max(0.0, ((px_ + py) / (2 * size)) * 1.15))
            base = [ETH_BLUE[i] + (ETH_PETROL[i] - ETH_BLUE[i]) * g for i in range(3)]
            if bg:
                wf = white / bg
                sf = semi / bg * SEMI
                col = [c + (255 - c) * min(1.0, wf + sf) for c in base]
            else:
                col = base
            row += bytes([int(round(c)) for c in col] + [int(round(255 * bg / n))])
        rows.append(bytes(row))
    return png(size, rows)


def png(size, rows) -> bytes:
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def ico(images: dict[int, bytes]) -> bytes:
    sizes = sorted(images)
    out = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    body = b""
    for s in sizes:
        data = images[s]
        out += struct.pack("<BBBBHHII", s if s < 256 else 0, s if s < 256 else 0, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        body += data
    return out + body


def main():
    os.makedirs(ASSETS, exist_ok=True)
    images = {s: render(s) for s in (16, 24, 32, 48, 64, 128, 256)}
    with open(os.path.join(ASSETS, "polytracker.ico"), "wb") as f:
        f.write(ico(images))
    for s in (32, 64, 128, 256):
        with open(os.path.join(ASSETS, f"polytracker-{s}.png"), "wb") as f:
            f.write(images[s])
    print("Logo gespeichert in", os.path.abspath(ASSETS))


if __name__ == "__main__":
    main()

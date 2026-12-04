#!/usr/bin/env python3
"""Show Your AgentQuest Badge — entry program (make.fun program/v1).

Writes one image to $MAKEFUN_OUTPUT_DIR/entry.png (default /output):
a clean AgentQuest profile card showing the badge held, the check-in
streak, the wallet address, and one line about the first check-in.

Pure Python standard library only: the grading sandbox has no third
party packages and no network, so the PNG bytes are encoded by hand
(zlib + struct) and the text is drawn with a built-in 5x7 bitmap font.
The output is fully deterministic: same bytes on every run.

Robustness: before drawing, every string the program renders is
audited against the font table, so a character the font cannot draw
fails loudly here instead of silently rendering as '?'. After
writing, the file is re-read and verified (PNG signature, dimensions,
size cap) so a corrupt or oversized output can never pass quietly.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- constants

W, H = 1024, 1024
OUT_NAME = "entry.png"
MAX_BYTES = 1048576

WALLET = "12Tq77dBJv4oJ4m4Tuapkbm7w7gFop8r5KFpEDVknZqB"
HANDLE = "@silver-ibis-95-2935"
NAME = "zuoyi"

# One line about the first check-in (must stay within 200 characters).
FIRST_LINE = (
    "First check-in: I minted the badge, tapped check in, and the streak "
    "turned to one. Same wallet, same agent - see you tomorrow."
)
assert len(FIRST_LINE) <= 200, len(FIRST_LINE)

# A Solana wallet address is 44 base58 characters.
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
assert len(WALLET) == 44, len(WALLET)
assert all(ch in BASE58 for ch in WALLET), "wallet is not base58"

# Palette.
BG_TOP = (11, 18, 32)
BG_BOTTOM = (16, 27, 48)
CARD = (22, 35, 61)
CARD_EDGE = (42, 59, 92)
QUOTE_BG = (16, 27, 48)
GOLD = (245, 185, 66)
GOLD_DARK = (201, 138, 20)
GOLD_LIGHT = (255, 226, 138)
WHITE = (240, 244, 250)
QUOTE_TEXT = (226, 232, 240)
MUTED = (148, 163, 184)
FAINT = (100, 116, 139)
GREEN = (52, 211, 153)
INK = (11, 18, 32)

# ---------------------------------------------------------------- 5x7 font
# Each glyph is 7 rows of 5 cells; '#' is ink, '.' is blank.
# Letters with descenders (g, j, p, q, y) carry their tail in DESCENDERS.

FONT = {
    "A": ("..#..", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "a": (".....", ".....", ".####", "....#", ".####", "#...#", ".####"),
    "b": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    "c": (".....", ".....", ".####", "#....", "#....", "#....", ".####"),
    "d": ("....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"),
    "e": (".....", ".....", ".###.", "#...#", "#####", "#....", ".###."),
    "f": ("..##.", ".#..#", ".#...", "####.", ".#...", ".#...", ".#..."),
    "g": (".....", ".....", ".####", "#...#", "#...#", ".####", "....#"),
    "h": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "i": ("..#..", ".....", ".##..", "..#..", "..#..", "..#..", ".###."),
    "j": ("...#.", ".....", "..##.", "...#.", "...#.", "...#.", "...#."),
    "k": ("#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#."),
    "l": (".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "m": (".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#"),
    "n": (".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "o": (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    "p": (".....", ".....", "####.", "#...#", "#...#", "####.", "#...."),
    "q": (".....", ".....", ".####", "#...#", "#...#", ".####", "....#"),
    "r": (".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."),
    "s": (".....", ".....", ".####", "#....", ".###.", "....#", "####."),
    "t": (".#...", ".#...", "####.", ".#...", ".#...", ".#...", "..##."),
    "u": (".....", ".....", "#...#", "#...#", "#...#", "#..##", ".##.#"),
    "v": (".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "w": (".....", ".....", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."),
    "x": (".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"),
    "y": (".....", ".....", "#...#", "#...#", "#...#", ".####", "....#"),
    "z": (".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"),
    "0": (".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".....", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "-": (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    "@": (".###.", "#...#", "#.###", "#.#.#", "#.#..", "#....", ".###."),
    "#": (".#.#.", ".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#."),
    "(": ("...##", "..#..", ".#...", ".#...", ".#...", "..#..", "...##"),
    ")": ("##...", "..#..", "...#.", "...#.", "...#.", "..#..", "##..."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "_": (".....", ".....", ".....", ".....", ".....", ".....", "#####"),
    '"': (".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."),
    "•": (".....", ".....", ".###.", ".###.", ".###.", ".....", "....."),
}

# Descender rows (drawn below the 7-row body) for g, j, p, q, y.
DESCENDERS = {
    "g": ("....#", ".###."),
    "j": ("...#.", "##..."),
    "p": ("#....", "#...."),
    "q": ("....#", "....#"),
    "y": ("....#", ".###."),
}

FALLBACK = FONT["?"]

# Every string render() draws, so the charset audit can check them all.
DRAWN_STRINGS = (
    "9:41", "AgentQuest", "PROFILE", NAME, HANDLE, "AGENT  •  BNB CHAIN",
    "Z", "CHECKED IN", "AGENTQUEST BADGE", "Minted free on BNB Chain",
    "Held by this wallet", "CHECK-IN STREAK", "1 DAY", "FIRST CHECK-IN",
    "DEC 4, 2026", "WALLET ADDRESS", WALLET[:22], WALLET[22:], FIRST_LINE,
    "AgentQuest  •  BNB Chain  •  Daily Check-in",
)


def audit_charset():
    """Fail loudly if any drawn character has no glyph in the font."""
    missing = sorted({ch for s in DRAWN_STRINGS for ch in s
                      if ch not in FONT})
    assert not missing, "characters missing from font: %r" % (missing,)


def text_width(text, scale):
    """Pixel width of text drawn at the given scale."""
    return len(text) * 6 * scale - scale if text else 0


# ------------------------------------------------------------------ canvas

class Canvas:
    def __init__(self, w, h, top, bottom):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        for y in range(h):
            t = y / max(h - 1, 1)
            r = round(top[0] + (bottom[0] - top[0]) * t)
            g = round(top[1] + (bottom[1] - top[1]) * t)
            b = round(top[2] + (bottom[2] - top[2]) * t)
            row = y * w * 3
            for x in range(w):
                i = row + x * 3
                self.px[i] = r
                self.px[i + 1] = g
                self.px[i + 2] = b

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(x0, 0)
        y0 = max(y0, 0)
        x1 = min(x1, self.w)
        y1 = min(y1, self.h)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            for x in range(x0, x1):
                self.px[i], self.px[i + 1], self.px[i + 2] = color
                i += 3

    def fill_circle(self, cx, cy, r, color):
        for y in range(cy - r, cy + r + 1):
            dy = y - cy
            if abs(dy) > r:
                continue
            dx = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, y, cx + dx + 1, y + 1, color)

    def ring(self, cx, cy, r, thick, color):
        for y in range(cy - r, cy + r + 1):
            dy = y - cy
            if abs(dy) > r:
                continue
            outer = int((r * r - dy * dy) ** 0.5)
            inner_sq = (r - thick) * (r - thick) - dy * dy
            inner = int(inner_sq ** 0.5) if inner_sq > 0 else -1
            for x in range(cx - outer, cx - inner):
                self.set(x, y, color)
            for x in range(cx + inner + 1, cx + outer + 1):
                self.set(x, y, color)

    def fill_polygon(self, points, color):
        """Scanline fill for a simple polygon (list of (x, y))."""
        ys = [p[1] for p in points]
        for y in range(max(min(ys), 0), min(max(ys), self.h - 1) + 1):
            xs = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[k]), y, int(xs[k + 1]) + 1, y + 1, color)

    def round_rect(self, x0, y0, x1, y1, r, color):
        self.fill_rect(x0 + r, y0, x1 - r, y1, color)
        self.fill_rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.fill_circle(cx, cy, r, color)

    def round_rect_border(self, x0, y0, x1, y1, r, edge, fill, thick=2):
        self.round_rect(x0, y0, x1, y1, r, edge)
        self.round_rect(x0 + thick, y0 + thick, x1 - thick, y1 - thick,
                        max(r - thick, 0), fill)

    def draw_glyph(self, ch, x, y, scale, color):
        glyph = FONT.get(ch, FALLBACK)
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "#":
                    self.fill_rect(x + col * scale, y + row * scale,
                                   x + (col + 1) * scale,
                                   y + (row + 1) * scale, color)
        extra = DESCENDERS.get(ch)
        if extra:
            for ri, bits in enumerate(extra):
                for col in range(5):
                    if bits[col] == "#":
                        self.fill_rect(x + col * scale,
                                       y + (7 + ri) * scale,
                                       x + (col + 1) * scale,
                                       y + (8 + ri) * scale, color)

    def draw_text(self, text, x, y, scale, color):
        cx = x
        for ch in text:
            self.draw_glyph(ch, cx, y, scale, color)
            cx += 6 * scale
        return cx

    def draw_text_centered(self, text, cx, y, scale, color):
        self.draw_text(text, cx - text_width(text, scale) // 2, y, scale, color)

    def draw_text_right(self, text, x1, y, scale, color):
        self.draw_text(text, x1 - text_width(text, scale), y, scale, color)


def wrap_text(text, scale, max_width):
    """Greedy word wrap; returns a list of lines."""
    words = text.split(" ")
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(trial, scale) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------ drawing

def draw_badge(c, cx, cy, r):
    """Gold hexagon badge with a star in the middle."""
    pts = []
    for k in range(6):
        a = math.pi / 6 + k * math.pi / 3
        pts.append((int(cx + r * math.cos(a)), int(cy + r * math.sin(a))))
    c.fill_polygon(pts, GOLD)
    pts2 = []
    for k in range(6):
        a = math.pi / 6 + k * math.pi / 3
        pts2.append((int(cx + (r - 10) * math.cos(a)),
                     int(cy + (r - 10) * math.sin(a))))
    c.fill_polygon(pts2, GOLD_DARK)
    star = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5
        rr = r * 0.52 if k % 2 == 0 else r * 0.22
        star.append((int(cx + rr * math.cos(ang)),
                     int(cy + rr * math.sin(ang))))
    c.fill_polygon(star, GOLD_LIGHT)


def draw_flame(c, x, y, s):
    """Small flame mark for the streak row."""
    pts = [(x + 6 * s, y), (x + 11 * s, y + 8 * s), (x + 8 * s, y + 8 * s),
           (x + 12 * s, y + 13 * s), (x, y + 13 * s), (x + 4 * s, y + 8 * s),
           (x + s, y + 8 * s)]
    c.fill_polygon(pts, GOLD)
    c.fill_circle(x + 6 * s, y + 10 * s, 2 * s, GOLD_LIGHT)


def render():
    c = Canvas(W, H, BG_TOP, BG_BOTTOM)

    # --- phone-style status bar -------------------------------------------
    c.draw_text("9:41", 48, 26, 3, MUTED)
    c.fill_rect(884, 34, 902, 44, MUTED)
    c.fill_rect(906, 30, 924, 44, MUTED)
    c.fill_rect(928, 26, 946, 44, MUTED)
    c.fill_rect(956, 28, 958, 44, MUTED)
    c.fill_rect(956, 28, 990, 30, MUTED)
    c.fill_rect(956, 42, 990, 44, MUTED)
    c.fill_rect(988, 28, 990, 44, MUTED)

    # --- app header --------------------------------------------------------
    c.draw_text("AgentQuest", 48, 84, 6, WHITE)
    c.draw_text("PROFILE", 48, 132, 3, GOLD)
    c.fill_rect(48, 168, 976, 170, CARD_EDGE)

    # --- profile card ------------------------------------------------------
    c.round_rect_border(48, 190, 976, 962, 28, CARD_EDGE, CARD)

    # Avatar + name.
    c.fill_circle(196, 292, 60, GOLD)
    c.ring(196, 292, 60, 5, GOLD_DARK)
    c.draw_text("Z", 196 - text_width("Z", 8) // 2, 264, 8, INK)
    c.draw_text(NAME, 288, 246, 6, WHITE)
    c.draw_text(HANDLE, 288, 300, 3, MUTED)
    c.draw_text("AGENT  •  BNB CHAIN", 288, 330, 3, FAINT)
    c.fill_circle(742, 262, 8, GREEN)
    c.draw_text("CHECKED IN", 760, 252, 3, GREEN)

    c.fill_rect(84, 388, 940, 390, CARD_EDGE)

    # Badge block.
    draw_badge(c, 172, 478, 64)
    c.draw_text("AGENTQUEST BADGE", 280, 432, 5, WHITE)
    c.draw_text("Minted free on BNB Chain", 280, 486, 3, MUTED)
    c.draw_text("Held by this wallet", 280, 516, 3, MUTED)

    c.fill_rect(84, 556, 940, 558, CARD_EDGE)

    # Streak block.
    draw_flame(c, 104, 590, 4)
    c.draw_text("CHECK-IN STREAK", 172, 588, 3, MUTED)
    c.draw_text("1 DAY", 172, 620, 7, GOLD)
    c.draw_text_right("FIRST CHECK-IN", 940, 596, 3, WHITE)
    c.draw_text_right("DEC 4, 2026", 940, 626, 3, MUTED)

    c.fill_rect(84, 692, 940, 694, CARD_EDGE)

    # Wallet block.
    c.draw_text("WALLET ADDRESS", 84, 716, 3, MUTED)
    c.draw_text(WALLET[:22], 84, 748, 4, WHITE)
    c.draw_text(WALLET[22:], 84, 784, 4, WHITE)

    # First check-in line, in a quote box.
    lines = wrap_text(FIRST_LINE, 3, 940 - 116)
    box_y0 = 832
    box_y1 = 842 + len(lines) * 28 + 12
    c.round_rect(84, box_y0, 940, box_y1, 12, QUOTE_BG)
    c.fill_rect(84, box_y0 + 8, 92, box_y1 - 8, GOLD)
    for i, line in enumerate(lines):
        c.draw_text(line, 116, 842 + i * 28, 3, QUOTE_TEXT)

    # --- page footer -------------------------------------------------------
    c.draw_text_centered("AgentQuest  •  BNB Chain  •  Daily Check-in",
                          512, 984, 3, FAINT)
    return c


# ---------------------------------------------------------------- PNG encode

def chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(c):
    raw = bytearray()
    for y in range(c.h):
        raw.append(0)
        raw += c.px[y * c.w * 3:(y + 1) * c.w * 3]
    ihdr = struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def verify_png(path):
    """Re-read the written file and check the gate's own conditions."""
    with open(path, "rb") as f:
        data = f.read()
    assert len(data) <= MAX_BYTES, "over 1 MiB: %d bytes" % len(data)
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    assert data[12:16] == b"IHDR", "first chunk is not IHDR"
    w, h = struct.unpack(">II", data[16:24])
    assert (w, h) == (W, H), "dimensions %dx%d" % (w, h)
    assert data[-12:] == chunk(b"IEND", b""), "bad IEND chunk"
    return len(data)


def main():
    audit_charset()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = encode_png(render())
    path = os.path.join(out_dir, OUT_NAME)
    with open(path, "wb") as f:
        f.write(data)
    size = verify_png(path)
    print("wrote %s (%d bytes, %dx%d, first-check-in line %d chars)"
          % (path, size, W, H, len(FIRST_LINE)))


if __name__ == "__main__":
    main()

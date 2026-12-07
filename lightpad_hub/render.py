"""Tiny 15x15 canvas, 3x5 pixel font and image helpers. No hardware or macOS deps."""
from __future__ import annotations

W = H = 15
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def dim(c, f):
    return tuple(int(v * f) for v in c)


_RAW_FONT = {
    "A": ".#./#.#/###/#.#/#.#", "B": "##./#.#/##./#.#/##.", "C": ".##/#../#../#../.##",
    "D": "##./#.#/#.#/#.#/##.", "E": "###/#../##./#../###", "F": "###/#../##./#../#..",
    "G": ".##/#../#.#/#.#/.##", "H": "#.#/#.#/###/#.#/#.#", "I": "###/.#./.#./.#./###",
    "J": "..#/..#/..#/#.#/.#.", "K": "#.#/#.#/##./#.#/#.#", "L": "#../#../#../#../###",
    "M": "#.#/###/###/#.#/#.#", "N": "##./#.#/#.#/#.#/#.#", "O": ".#./#.#/#.#/#.#/.#.",
    "P": "##./#.#/##./#../#..", "Q": ".#./#.#/#.#/##./.##", "R": "##./#.#/##./#.#/#.#",
    "S": ".##/#../.#./..#/##.", "T": "###/.#./.#./.#./.#.", "U": "#.#/#.#/#.#/#.#/###",
    "V": "#.#/#.#/#.#/#.#/.#.", "W": "#.#/#.#/###/###/#.#", "X": "#.#/#.#/.#./#.#/#.#",
    "Y": "#.#/#.#/.#./.#./.#.", "Z": "###/..#/.#./#../###",
    "0": "###/#.#/#.#/#.#/###", "1": ".#./##./.#./.#./###", "2": "##./..#/.#./#../###",
    "3": "##./..#/.##/..#/##.", "4": "#.#/#.#/###/..#/..#", "5": "###/#../##./..#/##.",
    "6": ".##/#../###/#.#/###", "7": "###/..#/.#./.#./.#.", "8": "###/#.#/###/#.#/###",
    "9": "###/#.#/###/..#/##.",
    ".": ".../.../.../.../.#.", ",": ".../.../.../.#./#..", ":": ".../.#./.../.#./...",
    "!": ".#./.#./.#./.../.#.", "?": "##./..#/.#./.../.#.", "-": ".../.../###/.../...",
    "'": ".#./.#./.../.../...", "/": "..#/..#/.#./#../#..", "_": ".../.../.../.../###",
    "+": ".../.#./###/.#./...", "(": ".#./#../#../#../.#.", ")": ".#./..#/..#/..#/.#.",
    "#": "#.#/###/#.#/###/#.#", "&": ".#./#.#/.#./#.#/.##",
    " ": "../../../../..",
}
FONT = {ch: spec.split("/") for ch, spec in _RAW_FONT.items()}

# 3x3 button glyphs (rows of '#'/'.')
CHEV_L = ["..#", ".#.", "..#"]
CHEV_R = ["#..", ".#.", "#.."]
PLAY = ["#..", "##.", "#.."]
PAUSE = ["#.#", "#.#", "#.#"]


class Canvas:
    def __init__(self):
        self.px = [[BLACK] * W for _ in range(H)]

    def set(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = c

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, c)

    def glyph(self, rows, x, y, c):
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch == "#":
                    self.set(x + dx, y + dy, c)

    def text(self, s, x, y, c):
        for ch in s.upper():
            g = FONT.get(ch, FONT["?"])
            self.glyph(g, x, y, c)
            x += len(g[0]) + 1

    def disc(self, cx, cy, r, c):
        for y in range(H):
            for x in range(W):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.set(x, y, c)

    def blit(self, grid, x, y):
        for dy, row in enumerate(grid):
            for dx, c in enumerate(row):
                self.set(x + dx, y + dy, c)


def text_columns(s):
    """Return the string as a list of 5-bool columns, for scrolling."""
    cols = []
    for ch in s.upper():
        g = FONT.get(ch, FONT["?"])
        for cx in range(len(g[0])):
            cols.append([g[r][cx] == "#" for r in range(5)])
        cols.append([False] * 5)
    return cols


def draw_marquee(canvas, cols, offset, x0, y0, width, color):
    """offset 0 = text just off the right edge; total run = len(cols) + width."""
    for i in range(width):
        idx = offset + i - width
        if 0 <= idx < len(cols):
            for r in range(5):
                if cols[idx][r]:
                    canvas.set(x0 + i, y0 + r, color)


def fit_image(pil, size):
    """Center-crop to square, resize, punch up colour (LEDs wash out). Returns grid[y][x] of RGB."""
    from PIL import Image, ImageEnhance

    im = pil.convert("RGB")
    w, h = im.size
    s = min(w, h)
    left, top = (w - s) // 2, (h - s) // 2
    im = im.crop((left, top, left + s, top + s)).resize((size, size), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(1.35)
    im = ImageEnhance.Contrast(im).enhance(1.1)
    return [[im.getpixel((x, y)) for x in range(size)] for y in range(size)]

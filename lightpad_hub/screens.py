"""v2 screens as pure functions: state in, 15x15 Canvas out. Mirrors the design canvas boards."""
from __future__ import annotations

import colorsys
import hashlib
import math

from .render import FONT, WHITE, Canvas, dim, draw_marquee

PAGE_COLORS = [(0, 200, 60), (45, 140, 255), (255, 40, 40), (255, 170, 0)]


def app_color(ident):
    h = int(hashlib.md5(ident.encode()).hexdigest()[:4], 16) / 65535
    r, g, b = colorsys.hsv_to_rgb(h, 0.85, 1.0)
    return (int(r * 255), int(g * 255), int(b * 255))


def tri_r(c, x, y, hh=7, col=WHITE):
    for r in range(hh):
        for i in range(min(r, hh - 1 - r) + 1):
            c.set(x + i, y + r, col)


def tri_l(c, x, y, hh=7, col=WHITE):
    for r in range(hh):
        for i in range(min(r, hh - 1 - r) + 1):
            c.set(x + 3 - i, y + r, col)


HANDSET = [".#####.", "##...##", "#.....#"]
CHECK = ["......#", ".....#.", "#...#..", ".#.#...", "..#...."]
ENVELOPE = ["#########", "##.....##", "#.#...#.#", "#..#.#..#", "#...#...#", "#.......#", "#########"]
BUBBLE = [".#####.", "#######", "#######", ".#####.", "#......"]
MAIL_GLYPH = ["#######", "##...##", "#.#.#.#", "#..#..#", "#######"]
PLANE = ["##.....", ".####..", "..#####", ".####..", "##....."]

# ident -> (glyph, colour, arrival pulse strength)
NOTIFY_STYLES = {
    "com.apple.MobileSMS": (BUBBLE, (50, 210, 90), 0.5),
    "com.apple.mail": (MAIL_GLYPH, (50, 100, 255), 0.25),
    "ru.keepcoder.Telegram": (PLANE, (80, 215, 240), 0.5),
}


def notify_style(ident, app):
    if ident in NOTIFY_STYLES:
        return NOTIFY_STYLES[ident]
    ch = (app or "?")[0].upper()
    return (FONT.get(ch, FONT["?"]), app_color(ident or app or "?"), 0.5)


# ---- Now Playing ---------------------------------------------------------
def playing(art, progress, feedback=None, show_progress=None):
    """art: 15x15 grid or None. feedback: None | prev | next | pause | play."""
    c = Canvas()
    if art:
        c.blit(art, 0, 0)
    else:
        for k, hgt in enumerate([4, 8, 6, 9, 5]):
            c.rect(3 + 2 * k, 3 + 9 - hgt, 1, hgt, (30, 70, 45))
    if feedback:
        c.px = [[dim(p, 0.3) for p in row] for row in c.px]
        if feedback == "prev":
            tri_l(c, 3, 4); tri_l(c, 8, 4)
        elif feedback == "next":
            tri_r(c, 3, 4); tri_r(c, 8, 4)
        elif feedback == "pause":
            c.rect(5, 4, 2, 7, WHITE); c.rect(8, 4, 2, 7, WHITE)
        elif feedback == "play":
            tri_r(c, 5, 4)
    if show_progress is None:
        show_progress = bool(art or feedback)
    if show_progress:
        for x in range(15):
            c.px[14][x] = WHITE if x < round(progress * 15) else dim(c.px[14][x], 0.35)
    return c


# ---- Apps ----------------------------------------------------------------
def _avg(grid):
    px = [p for row in grid for p in row]
    return tuple(sum(p[i] for p in px) // len(px) for i in range(3))


def apps(items, icons, pressed=None):
    """items: list of dicts (<=9); icons: parallel list of 3x3 grids or None."""
    c = Canvas()
    for i, item in enumerate(items[:9]):
        tx, ty = (i % 3) * 5, (i // 3) * 5
        icon = icons[i] if i < len(icons) else None
        color = tuple(item.get("color", app_color(item.get("app") or item.get("name", "x"))))
        if pressed == i:
            c.rect(tx, ty, 5, 5, dim(_avg(icon) if icon else color, 0.8))
        if icon:
            c.blit(icon, tx + 1, ty + 1)
        else:
            c.rect(tx + 1, ty + 1, 3, 3, color)
    return c


# ---- Call ----------------------------------------------------------------
def call(state, p=0.0):
    """state: nocall | incall | hold | done. p = hold progress 0-1."""
    c = Canvas()
    cx = cy = 7
    for y in range(15):
        for x in range(15):
            d = math.hypot(x - cx, y - cy)
            ang = (math.degrees(math.atan2(x - cx, -(y - cy))) % 360) / 360
            if 6.0 <= d <= 7.4:
                if state == "done":
                    c.set(x, y, (0, 200, 80))
                elif state == "nocall":
                    c.set(x, y, (40, 40, 46))
                else:
                    c.set(x, y, WHITE if (state == "hold" and ang <= p) else (90, 12, 12))
            elif d <= 5.3:
                c.set(x, y, {"nocall": (70, 70, 78), "incall": (220, 25, 25),
                             "hold": (255, 40, 40), "done": (0, 200, 80)}[state])
    glyph, x0, y0 = (CHECK, 4, 5) if state == "done" else (HANDSET, 4, 6)
    c.glyph(glyph, x0, y0, (150, 150, 158) if state == "nocall" else WHITE)
    return c


# ---- Notifications -------------------------------------------------------
def _glyph_xy(glyph, y_base):
    return 7 - len(glyph[0]) // 2, y_base + (5 - len(glyph)) // 2


def notice(stage, glyph, color, arrive, cols=None, offset=0):
    c = Canvas()
    if stage == "arrive":
        c.rect(0, 0, 15, 15, dim(color, arrive))
        edge = dim(color, 1.0 if arrive >= 0.5 else 0.6)
        for i in range(15):
            for px, py in ((i, 0), (i, 14), (0, i), (14, i)):
                c.set(px, py, edge)
        x, y = _glyph_xy(glyph, 5)
        c.glyph(glyph, x, y, WHITE)
    else:
        c.rect(0, 0, 15, 7, color)
        x, y = _glyph_xy(glyph, 1)
        c.glyph(glyph, x, y, WHITE)
        draw_marquee(c, cols, offset, 0, 8, 15, WHITE)
        frac = min(1.0, offset / (len(cols) + 15))
        for xx in range(15):
            c.set(xx, 14, (110, 110, 110) if xx < round(frac * 15) else (35, 35, 35))
    return c


def inbox(notes):
    c = Canvas()
    for i, n in enumerate(notes[:5]):
        _, col, _ = notify_style(n.ident, n.app)
        y = i * 3
        c.rect(0, y, 3, 2, col if n.unread else dim(col, 0.35))
        bar = max(3, min(10, 2 + len(n.ticker) // 6))
        c.rect(4, y, bar, 2, (200, 200, 200) if n.unread else (50, 50, 50))
    return c


# ---- Page switch splash --------------------------------------------------
def nav(page):
    c = Canvas()
    col = PAGE_COLORS[page]
    if page == 0:
        for k, hgt in enumerate([4, 8, 6, 9, 5]):
            c.rect(3 + 2 * k, 3 + 9 - hgt, 1, hgt, col)
    elif page == 1:
        for x, y in ((3, 3), (8, 3), (3, 8), (8, 8)):
            c.rect(x, y, 4, 4, col)
    elif page == 2:
        c.disc(7, 7, 4.3, col)
        c.glyph(HANDSET, 4, 6, WHITE)
    else:
        c.glyph(ENVELOPE, 3, 4, col)
    for i in range(4):
        c.set(4 + 2 * i, 13, WHITE if i == page else (60, 60, 60))
    return c


# ---- Meeting countdown ---------------------------------------------------
def _big(c, ch, x, y, col):
    for dy, row in enumerate(FONT[ch]):
        for dx, v in enumerate(row):
            if v == "#":
                c.rect(x + dx * 2, y + dy * 2, 2, 2, col)


def countdown(remaining, lead_secs, blink=True):
    """remaining seconds until start (<= 0 means starting now). Minutes in big digits; seconds in the last minute."""
    c = Canvas()
    if remaining <= 0:
        col = (0, 220, 90) if blink else (0, 90, 40)
        c.text("NOW", 2, 5, col)
        c.rect(0, 12, 15, 2, col)
        return c
    col = (60, 150, 255) if remaining > 300 else (255, 170, 30) if remaining > 120 else (255, 50, 50)
    if remaining > 60:
        n, unit = int((remaining + 59) // 60), "m"
    else:
        n, unit = int(remaining), "s"
    t = str(n)
    x = 7 - (len(t) * 7 - 1) // 2
    for ch in t:
        _big(c, ch, x, 1, col)
        x += 7
    full = 60.0 if unit == "s" else max(1.0, float(lead_secs))
    lit = max(1, round(15 * min(1.0, remaining / full)))
    c.rect(0, 13, lit, 1, col)
    if unit == "s":
        c.rect(0, 12, 1, 1, col)
    return c

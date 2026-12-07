"""Draws every screen at true 15x15 resolution into docs/screens.png (no pad or Mac needed).
Run:  python scripts/render_docs.py"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw, ImageFont

from lightpad_hub import screens
from lightpad_hub.notifications import Note
from lightpad_hub.render import fit_image, text_columns

CELL, GAP, PAD = 14, 3, 14


def pad_image(canvas):
    n = 15 * CELL + 14 * GAP + 2 * PAD
    im = Image.new("RGB", (n, n), (28, 28, 32))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, n - 1, n - 1), 26, fill=(44, 44, 50))
    for y in range(15):
        for x in range(15):
            c = canvas.px[y][x]
            x0, y0 = PAD + x * (CELL + GAP), PAD + y * (CELL + GAP)
            d.rounded_rectangle((x0, y0, x0 + CELL, y0 + CELL), 4, fill=c if c != (0, 0, 0) else (14, 14, 16))
    return im


def sample_art():
    im = Image.new("RGB", (300, 300))
    for y in range(300):
        for x in range(300):
            im.putpixel((x, y), (min(255, 40 + x), 60 + y // 3, 200 - x // 2))
    ImageDraw.Draw(im).ellipse((90, 90, 210, 210), fill=(255, 190, 60))
    return fit_image(im, 15)


def main():
    apps = [{"name": n} for n in ("Zoom", "Slack", "Mail", "Calendar", "Notion", "Terminal", "Chrome", "Focus", "Meet")]
    notes = [Note("Messages", "com.apple.MobileSMS", "Sam", "lunch tomorrow?"),
             Note("Mail", "com.apple.mail", "Jo", "x", sub="Re: Thursday plan"),
             Note("Telegram", "ru.keepcoder.Telegram", "Alex", "call me when you can", unread=False)]
    glyph, color, arrive = screens.notify_style("com.apple.MobileSMS", "Messages")
    cols = text_columns("SAM - LUNCH TOMORROW?")
    shots = [("Now Playing", screens.playing(sample_art(), 0.4, None, show_progress=True)),
             ("Apps", screens.apps(apps, [None] * 9)),
             ("Call: in a call", screens.call("incall")), ("Call: holding", screens.call("hold", 0.6)),
             ("Notification", screens.notice("arrive", glyph, color, arrive)),
             ("Notification ticker", screens.notice("ticker", glyph, color, arrive, cols, 6)),
             ("Inbox", screens.inbox(notes)), ("Meeting in 7 min", screens.countdown(420, 600)),
             ("Meeting: last minute", screens.countdown(30, 600))]
    tiles = [pad_image(c) for _, c in shots]
    w, h = tiles[0].size
    cols_n = 3
    rows_n = (len(tiles) + cols_n - 1) // cols_n
    font = ImageFont.load_default()
    sheet = Image.new("RGB", (cols_n * (w + 24) + 24, rows_n * (h + 52) + 24), (246, 245, 241))
    d = ImageDraw.Draw(sheet)
    for i, (label, _) in enumerate(shots):
        x, y = 24 + (i % cols_n) * (w + 24), 24 + (i // cols_n) * (h + 52)
        sheet.paste(tiles[i], (x, y))
        d.text((x, y + h + 10), label, fill=(40, 40, 46), font=font)
    out = Path(__file__).resolve().parents[1] / "docs" / "screens.png"
    sheet.save(out)
    print("wrote", out)


main()

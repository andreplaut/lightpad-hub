"""App/URL/Shortcut/command launching and tiny app-icon rendering."""
from __future__ import annotations

import io
import subprocess


def run(item):
    """item has exactly one of: app, url, shortcut, cmd."""
    if "app" in item:
        subprocess.Popen(["open", "-a", item["app"]])
    elif "url" in item:
        subprocess.Popen(["open", item["url"]])
    elif "shortcut" in item:  # anything you can build in the macOS Shortcuts app
        subprocess.Popen(["shortcuts", "run", item["shortcut"]])
    elif "cmd" in item:
        subprocess.Popen(["/bin/zsh", "-c", item["cmd"]])


def icon_grid(item, size=4):
    """The app's real icon boiled down to size x size pixels, or None."""
    name = item.get("app")
    if not name:
        return None
    try:
        from AppKit import NSBitmapImageRep, NSPNGFileType, NSWorkspace
        from PIL import Image

        ws = NSWorkspace.sharedWorkspace()
        path = ws.fullPathForApplication_(name)
        if not path:
            return None
        img = ws.iconForFile_(path)
        img.setSize_((64, 64))
        rep = NSBitmapImageRep.imageRepWithData_(img.TIFFRepresentation())
        png = bytes(rep.representationUsingType_properties_(NSPNGFileType, None))
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
        bg.alpha_composite(im)
        from PIL import ImageEnhance
        small = bg.convert("RGB").resize((size, size), Image.BOX)
        small = ImageEnhance.Brightness(ImageEnhance.Color(small).enhance(1.5)).enhance(1.2)
        return [[small.getpixel((x, y)) for x in range(size)] for y in range(size)]
    except Exception:
        return None

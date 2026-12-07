"""`lightpad-hub doctor`: checks every dependency and permission the hub uses and says what to fix."""
from __future__ import annotations

import importlib
import sys

OK, BAD, SKIP = "[ok]  ", "[FIX] ", "[--]  "


def _line(tag, msg, fix=""):
    print(f"{tag}{msg}")
    if fix:
        print(f"       -> {fix}")


def run_doctor(cfg, cfg_path=None):
    if sys.platform != "darwin":
        print("Lightpad Hub runs on macOS only (it uses AppleScript, EventKit and the macOS notification database).")
        return
    print(f"Config: {cfg_path}")
    for mod, pkg in (("mido", "mido"), ("rtmidi", "python-rtmidi"), ("PIL", "Pillow"), ("AppKit", "pyobjc-framework-Cocoa"),
                     ("Quartz", "pyobjc-framework-Quartz"), ("EventKit", "pyobjc-framework-EventKit")):
        try:
            importlib.import_module(mod)
            _line(OK, f"python package {pkg}")
        except Exception:
            _line(BAD, f"python package {pkg} is missing", "pip install -e .   (or pip install -r requirements.txt)")

    # Pad
    try:
        import mido
        hint = cfg.get("pad", {}).get("port_hint", "lightpad").lower()
        outs = [n for n in mido.get_output_names() if hint in n.lower()]
        ins = [n for n in mido.get_input_names() if hint in n.lower()]
        if outs and ins:
            _line(OK, f"Lightpad found over MIDI ({outs[0]})")
        else:
            _line(BAD, "no Lightpad MIDI port found",
                  "plug it in, open ROLI Dashboard once and load littlefoot/LightpadHub.littlefoot, then quit Dashboard "
                  "(only one app can hold the pad). `lightpad-hub ports` lists what macOS sees.")
    except Exception as e:
        _line(BAD, f"MIDI check failed: {e}")

    # Calendar
    mc = cfg.get("meetings", {})
    if mc.get("enabled", True):
        try:
            from . import meetings
            if meetings._access():
                _line(OK, "calendar access granted (meeting countdown)")
            else:
                _line(BAD, "calendar access denied",
                      "System Settings > Privacy & Security > Calendars: allow your terminal, or set [meetings] enabled = false")
        except Exception as e:
            _line(BAD, f"calendar check failed: {e}")
    else:
        _line(SKIP, "meeting countdown disabled in config")

    # Notifications
    try:
        from .notifications import NotificationWatcher
        w = NotificationWatcher()
        if not w.path:
            _line(BAD, "notification database not found (macOS version differs?)", "notification previews will stay empty")
        else:
            w.poll()
            if w.error:
                _line(BAD, f"cannot read notifications: {w.error}",
                      "System Settings > Privacy & Security > Full Disk Access: allow your terminal, then restart it")
            else:
                _line(OK, "notification database readable")
    except Exception as e:
        _line(BAD, f"notification check failed: {e}")

    # Cider
    from . import media
    media.configure(cfg.get("media", {}))
    if "cider" in media.CFG["players"]:
        r = media._cider_raw()
        if r:
            _line(OK, f"Cider API answered (now playing: {r[1].get('name')!r})")
        else:
            _line(SKIP, "Cider not reachable (fine if you don't use it)",
                  "Cider > Settings > Connectivity: enable the API; if tokens are required put yours in [media] cider_token")

    # Apps
    try:
        from AppKit import NSWorkspace
        ws = NSWorkspace.sharedWorkspace()
        for item in cfg.get("apps", [])[:9]:
            if item.get("app"):
                if ws.fullPathForApplication_(item["app"]):
                    _line(OK, f"tile {item['name']!r}: app {item['app']!r} found")
                else:
                    _line(BAD, f"tile {item['name']!r}: no app named {item['app']!r}",
                          "use the exact name shown in Finder > Applications (without .app)")
    except Exception:
        pass
    print("\nAlso: macOS will ask once for Automation access (Music, Spotify, Chrome...) the first time each is used; allow it.")

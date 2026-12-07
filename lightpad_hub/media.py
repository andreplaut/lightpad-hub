"""Now-playing info + artwork (Music, Spotify) and system media keys (anything)."""
from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import time
import urllib.request


def osa(script, timeout=5):
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


# `application "X" is running` first, so we never launch an app just by asking about it.
_INFO = """
if application "%APP%" is running then
  tell application "%APP%"
    try
      set s to player state as text
      if s is "stopped" then return ""
      set p to "0"
      set d to "0"
      try
        set p to (round (player position) rounding down) as text
      end try
      try
        set d to (round (%DUR%) rounding down) as text
      end try
      return s & "|||" & (name of current track) & "|||" & (artist of current track) & "|||" & (album of current track) & "|||" & p & "|||" & d
    end try
  end tell
end if
return ""
"""


def _num(s):
    try:
        return int(s)
    except ValueError:
        return 0


# ---- Cider (Apple Music client with a local HTTP API; enable it in Cider: Settings > Connectivity) ----
CFG = {"players": ["cider", "spotify", "music"], "cider_port": 10767, "cider_token": os.environ.get("CIDER_TOKEN", "")}


def configure(media_cfg):
    """Apply the [media] section of config.toml."""
    if not media_cfg:
        return
    if media_cfg.get("players"):
        CFG["players"] = [str(p).lower() for p in media_cfg["players"]]
    if media_cfg.get("cider_port"):
        CFG["cider_port"] = int(media_cfg["cider_port"])
    if media_cfg.get("cider_token"):
        CFG["cider_token"] = str(media_cfg["cider_token"])


# Cider has shipped two local APIs; we try both and remember the one that answers.
#   v2: http://127.0.0.1:10767/api/v1/playback/{now-playing,is-playing,playpause,next,previous}   (header: apitoken)
#   v3: http://localhost:10769/{currentPlayingSong,isPlaying,playPause,next,previous}
_flavor = None


def _http(url, post=False, timeout=1.5):
    req = urllib.request.Request(url, data=b"" if post else None, method="POST" if post else "GET",
                                 headers={"User-Agent": "lightpad-hub"})
    if CFG["cider_token"]:
        req.add_header("apptoken", CFG["cider_token"])
        req.add_header("apitoken", CFG["cider_token"])   # older Cider versions
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
    return json.loads(body) if body else {}


def _cider(path, post=False, timeout=1.5):
    """v2 call (kept for tests and the diagnostic)."""
    return _http(f"http://127.0.0.1:{CFG['cider_port']}/api/v1/playback/{path}", post, timeout)


def _art_url(art):
    url = (art or {}).get("url") or "" if isinstance(art, dict) else ""
    return (url.replace("{w}", "300").replace("{h}", "300").replace("{f}", "jpg").replace("{c}", "bb"))


def _cider_raw():
    """Returns (flavor, info dict, is_playing) from whichever API answers, or None."""
    global _flavor
    tries = {"v2": lambda: (_cider("now-playing").get("info") or {}, None),
             "v3": lambda: (_http("http://localhost:10769/currentPlayingSong").get("info") or {}, None)}
    for fl in ([_flavor] if _flavor else []) + [f for f in tries if f != _flavor]:
        try:
            info, _ = tries[fl]()
        except Exception:
            continue
        if not info.get("name"):
            continue
        playing = info.get("isPlaying")
        if playing is None and info.get("status"):
            playing = info["status"] == "playing"
        if playing is None:
            try:
                playing = bool((_cider("is-playing") if fl == "v2" else _http("http://localhost:10769/isPlaying"))
                               .get("is_playing", False))
            except Exception:
                playing = True
        _flavor = fl
        return fl, info, bool(playing)
    return None


def _cider_info():
    r = _cider_raw()
    if not r:
        return None
    _, i, playing = r
    title = i.get("name") or ""
    album = i.get("albumName") or ""
    return dict(app="Cider", state="playing" if playing else "paused", title=title,
                artist=i.get("artistName") or "", album=album, key=("Cider", title, album),
                pos=int(i.get("currentPlaybackTime") or 0), dur=int((i.get("durationInMillis") or 0) / 1000),
                t0=time.time(), art_url=_art_url(i.get("artwork")))


def now_playing():
    """Returns dict(app, state, title, artist, album, key, pos, dur, t0) or None (pos/dur in seconds).
    Picks the playing source; ties and all-paused go to the order in [media] players (Cider first by default)."""
    found = []
    order = CFG["players"]
    if "cider" in order:
        ci = _cider_info()
        if ci:
            found.append(ci)
    for app in ("Spotify", "Music"):
        if app.lower() not in order:
            continue
        dur_expr = "(duration of current track) / 1000" if app == "Spotify" else "duration of current track"
        out = osa(_INFO.replace("%APP%", app).replace("%DUR%", dur_expr))
        parts = out.split("|||")
        if len(parts) == 6:
            state, title, artist, album, pos, dur = parts
            found.append(dict(app=app, state=state, title=title, artist=artist, album=album,
                              key=(app, title, album), pos=_num(pos), dur=_num(dur), t0=time.time()))
    if not found:
        return None
    found.sort(key=lambda i: (i["state"] != "playing", order.index(i["app"].lower())))
    return found[0]


def artwork(info):
    """Returns a PIL image or None."""
    from PIL import Image

    try:
        if info["app"] == "Cider":
            if not info.get("art_url"):
                return None
            req = urllib.request.Request(info["art_url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                img = Image.open(io.BytesIO(r.read()))
            img.load()
            return img
        if info["app"] == "Spotify":
            url = osa('tell application "Spotify" to return artwork url of current track')
            if not url.startswith("http"):
                return None
            with urllib.request.urlopen(url, timeout=6) as r:
                return Image.open(io.BytesIO(r.read()))
        fd, path = tempfile.mkstemp(suffix=".img")
        os.close(fd)
        try:
            osa(f"""
set f to POSIX file "{path}"
tell application "Music"
  set d to raw data of artwork 1 of current track
end tell
set fh to open for access f with write permission
set eof fh to 0
write d to fh
close access fh
""")
            if os.path.getsize(path) == 0:
                return None
            img = Image.open(path)
            img.load()
            return img
        finally:
            os.unlink(path)
    except Exception as e:
        if info.get("app") == "Cider":
            print(f"[media] Cider artwork fetch failed: {e} ({info.get('art_url')})")
        return None


_KEYS = {"play": 16, "next": 17, "prev": 18}  # NX_KEYTYPE_PLAY / NEXT / PREVIOUS


def media_key(name):
    """Press a hardware media key. Works for whatever app currently owns media keys."""
    from AppKit import NSEvent, NSSystemDefined  # pyobjc
    import Quartz

    key = _KEYS[name]
    for down in (True, False):
        flags = 0xA00 if down else 0xB00
        ev = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            NSSystemDefined, (0, 0), flags, 0, 0, 0, 8, (key << 16) | flags, -1
        )
        Quartz.CGEventPost(0, ev.CGEvent())  # 0 = kCGHIDEventTap


def control(name, info=None):
    """play/next/prev. Cider has its own API (media keys might reach Music instead); everything else uses media keys."""
    if info and info.get("app") == "Cider":
        try:
            if _flavor == "v3":
                _http("http://localhost:10769/" + {"play": "playPause", "next": "next", "prev": "previous"}[name])
            else:
                _cider({"play": "playpause", "next": "next", "prev": "previous"}[name], post=True)
            return
        except Exception as e:
            print(f"[media] Cider control failed ({e}); falling back to media key")
    media_key(name)


def diagnose():
    """python -m lightpad_hub cider: shows what Cider's API returns and whether the artwork downloads."""
    r = _cider_raw()
    if not r:
        print("No answer from Cider on port 10767 (v2 API) or 10769 (v3 API).")
        print("Is Cider running, a song loaded, and the API switched on (Settings > Connectivity)? If you use an API token, set cider_token in config.toml.")
        return
    fl, info, playing = r
    print(f"Cider API {fl} answered. playing={playing} title={info.get('name')!r} artist={info.get('artistName')!r}")
    art = info.get("artwork")
    print("artwork field:", json.dumps(art)[:300] if art else "MISSING")
    ci = _cider_info()
    print("artwork url used:", ci["art_url"] or "(none)")
    img = artwork(ci)
    print("artwork download:", f"ok {img.size}" if img else "FAILED (see message above)")
    print("other fields in info:", ", ".join(sorted(info.keys())))

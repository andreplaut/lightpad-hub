"""The hub (v2): four full-screen pages, Mode button switches pages, background pollers, render loop."""
from __future__ import annotations

import threading
import time

from . import calls, launcher, media, meetings, screens
from .notifications import NotificationWatcher
from .pad import Pad
from .render import fit_image, text_columns

PLAY_PAGE, APPS_PAGE, CALL_PAGE, INBOX_PAGE = range(4)
HOLD_SECS = 0.8            # hold on the Call page this long to hang up
SPLASH_SECS = 0.6          # page icon flash after pressing Mode
FEEDBACK_SECS = 0.5        # glyph after a media tap
PULSE_SECS = 0.6           # colour pulse when a notification arrives
TICKER_COLS_PER_SEC = 9
DONE_SECS = 1.5
NOW_SECS = 20              # how long "NOW" stays after a meeting starts


class Hub:
    def __init__(self, cfg):
        self.cfg = cfg
        media.configure(cfg.get("media", {}))
        self.pad = Pad(cfg.get("pad", {}).get("port_hint", "lightpad"))
        self.apps = (cfg.get("apps") or [])[:9]
        self.icons = [None] * 9
        self.extra_quit = cfg.get("calls", {}).get("quit_apps", [])
        self.page = PLAY_PAGE
        self.splash_until = 0.0
        self.media_info = None
        self.art = None
        self.in_call = False
        self._art_key = None
        self._art_try = 0.0
        self.notes = []            # newest first
        self.overlay = None        # dict(cols, glyph, color, arrive, start)
        self.hold = None           # None | start time (float) | "fired"
        self.done_until = 0.0
        self.feedback = None       # (kind, until)
        self.pressed = (-1, 0.0)   # (tile index, until)
        self.notif = NotificationWatcher()
        mc = cfg.get("meetings", {})
        self.meet_on = mc.get("enabled", True)
        self.lead = int(mc.get("lead_minutes", 10)) * 60
        self.meet_cals = mc.get("calendars") or None
        self.next_meeting = None
        self.dismissed = set()

    # ---- background pollers -------------------------------------------------
    def _loop(self, fn, every):
        while True:
            try:
                fn()
            except Exception as e:
                print(f"[hub] {fn.__name__} error: {e}")
            time.sleep(every)

    def _poll_media(self):
        info = media.now_playing()
        old = self.media_info
        self.media_info = info
        now = time.time()
        if info is None:
            self.art = None
            self._art_key = None
            return
        changed = self._art_key != info["key"]
        if changed or (self.art is None and now - self._art_try > 8):   # retry if the first attempt failed
            self._art_try = now
            self._art_key = info["key"]
            img = media.artwork(info)
            self.art = fit_image(img, 15) if img else None
            if changed or img is None:
                print(f"[hub] artwork for {info['title']!r} ({info['app']}): {'ok' if img else 'none found'}")

    def _poll_notes(self):
        for n in self.notif.poll():
            self.notes.insert(0, n)
            del self.notes[8:]
            self.auto_inbox()
            self.show_note(n)

    def _poll_meetings(self):
        if self.meet_on:
            self.next_meeting = meetings.next_meeting(self.lead + 60, self.meet_cals)

    def auto_inbox(self):
        """A new notification jumps to the Inbox page (but never interrupts a hang-up hold)."""
        if self.page != INBOX_PAGE and not isinstance(self.hold, float):
            self.page = INBOX_PAGE
            self.hold = None

    def countdown_left(self, now):
        """Seconds until the meeting if its countdown should be showing, else None."""
        m = self.next_meeting
        if not m or m["id"] in self.dismissed or isinstance(self.hold, float):
            return None
        left = m["start"] - now
        return left if -NOW_SECS < left <= self.lead else None

    def _poll_calls(self):
        self.in_call = calls.in_call(self.extra_quit)

    def _load_icons(self):
        self.icons = [launcher.icon_grid(item, 3) for item in self.apps] + [None] * (9 - len(self.apps))

    def show_note(self, n, now=None):
        glyph, color, arrive = screens.notify_style(n.ident, n.app)
        self.overlay = dict(cols=text_columns(n.ticker[:120]), glyph=glyph, color=color, arrive=arrive,
                            start=now if now is not None else time.time())

    # ---- input ----------------------------------------------------------------
    def set_page(self, p, now=None):
        now = now if now is not None else time.time()
        if self.page == INBOX_PAGE:
            for n in self.notes:
                n.unread = False
        self.page = p % 4
        self.hold = None
        self.overlay = None
        self.splash_until = now + SPLASH_SECS

    def _bg(self, fn, *a):
        threading.Thread(target=self._safe, args=(fn, *a), daemon=True).start()

    def _safe(self, fn, *a):
        try:
            fn(*a)
        except Exception as e:
            print(f"[hub] {getattr(fn, '__name__', fn)} failed: {e}")

    def on_event(self, kind, row, col, now=None):
        now = now if now is not None else time.time()
        if kind == "mode":
            if self.countdown_left(now) is not None:
                self.dismissed.add(self.next_meeting["id"])
            self.set_page(self.page + 1, now)
            return
        if kind == "up":
            self.hold = None
            return
        if now < self.splash_until:
            return
        if self.overlay:
            self.overlay = None
            return
        if self.countdown_left(now) is not None:
            self.dismissed.add(self.next_meeting["id"])
            return
        if self.page == PLAY_PAGE:
            zone = min(2, col // 5)
            playing = bool(self.media_info and self.media_info["state"] == "playing")
            kind_fb = ("prev", "pause" if playing else "play", "next")[zone]
            self.feedback = (kind_fb, now + FEEDBACK_SECS)
            self._bg(media.control, ("prev", "play", "next")[zone], self.media_info)
        elif self.page == APPS_PAGE:
            idx = (row // 5) * 3 + col // 5
            if idx < len(self.apps):
                self.pressed = (idx, now + 0.25)
                self._bg(launcher.run, self.apps[idx])
        elif self.page == CALL_PAGE:
            self.hold = now
        elif self.page == INBOX_PAGE:
            idx = row // 3
            if idx < len(self.notes):
                self.show_note(self.notes[idx], now)

    def _hang_up(self):
        done = calls.hang_up(self.extra_quit)
        print("[hub] hang up:", done or "no call found")
        self.in_call = False

    # ---- rendering --------------------------------------------------------------
    def render(self, now=None):
        now = now if now is not None else time.time()
        if now < self.splash_until:
            return screens.nav(self.page)
        if self.overlay:
            c = self._overlay(now)
            if c:
                return c
        left = self.countdown_left(now)
        if left is not None:
            return screens.countdown(left, self.lead, int(now * 2) % 2 == 0)
        if self.page == PLAY_PAGE:
            return self._play(now)
        if self.page == APPS_PAGE:
            idx, until = self.pressed
            return screens.apps(self.apps, self.icons, idx if now < until else None)
        if self.page == CALL_PAGE:
            return self._call(now)
        return screens.inbox(self.notes)

    def _play(self, now):
        info = self.media_info
        prog = 0.0
        if info and info.get("dur"):
            pos = info["pos"] + ((now - info["t0"]) if info["state"] == "playing" else 0)
            prog = max(0.0, min(1.0, pos / info["dur"]))
        fb = self.feedback[0] if self.feedback and now < self.feedback[1] else None
        return screens.playing(self.art, prog, fb, show_progress=info is not None)

    def _call(self, now):
        if now < self.done_until:
            return screens.call("done")
        start = self.hold if isinstance(self.hold, float) else None
        if start is not None:
            p = (now - start) / HOLD_SECS
            if p >= 1.0:
                self.hold = "fired"       # once per press; re-armed on touch-up
                self.done_until = now + DONE_SECS
                self._bg(self._hang_up)
                return screens.call("done")
            return screens.call("hold", p)
        return screens.call("incall" if self.in_call else "nocall")

    def _overlay(self, now):
        o = self.overlay
        t = now - o["start"]
        if t < PULSE_SECS:
            return screens.notice("arrive", o["glyph"], o["color"], o["arrive"])
        offset = int((t - PULSE_SECS) * TICKER_COLS_PER_SEC)
        if offset > len(o["cols"]) + 15:
            self.overlay = None
            return None
        return screens.notice("ticker", o["glyph"], o["color"], o["arrive"], o["cols"], offset)

    # ---- main loop ----------------------------------------------------------------
    def run(self):
        for fn, every in ((self._poll_media, 1.5), (self._poll_notes, 2.0),
                          (self._poll_calls, 3.0), (self._poll_meetings, 20.0), (self._load_icons, 3600)):
            threading.Thread(target=self._loop, args=(fn, every), daemon=True).start()
        print("[hub] running. Mode button switches pages. Ctrl-C to stop.")
        last_try = 0.0
        while True:
            if not self.pad.out and time.time() - last_try > 2:
                last_try = time.time()
                if not self.pad.connect() and int(last_try) % 20 == 0:
                    print("[hub] waiting for Lightpad (is the program loaded in Dashboard?)")
            for kind, row, col in self.pad.poll_events():
                self.on_event(kind, row, col)
            self.pad.show(self.render())
            time.sleep(0.04)

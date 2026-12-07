"""Hub logic without hardware: page switching, tap zones, hold-to-hang-up, notification flow."""
import time

from lightpad_hub import app as appmod, calls, launcher, media
from lightpad_hub.app import Hub, CALL_PAGE, INBOX_PAGE, PLAY_PAGE, APPS_PAGE
from lightpad_hub.notifications import Note
from lightpad_hub.render import W, H


def sync(hub):  # run background work inline for tests
    hub._bg = lambda fn, *a: fn(*a)


def lit_count(c):
    return sum(1 for row in c.px for p in row if p != (0, 0, 0))


def test_mode_cycles_pages_and_splashes():
    h = Hub({}); t = 100.0
    seen = []
    for _ in range(5):
        h.on_event("mode", 0, 0, t)
        seen.append(h.page)
        assert h.render(t + 0.1).px[13][4 + 2 * h.page] == (255, 255, 255)  # splash dot for the new page
        assert h.render(t + 1.0) is not None
        t += 2
    assert seen == [1, 2, 3, 0, 1]


def test_play_tap_zones_send_keys_and_show_feedback():
    h = Hub({}); sync(h); keys = []
    media.media_key = keys.append
    h.media_info = {"state": "playing", "pos": 10, "dur": 100, "t0": 0, "key": 1}
    for col, key, fb in ((1, "prev", "prev"), (7, "play", "pause"), (13, "next", "next")):
        h.on_event("down", 5, col, 10.0)
        assert keys[-1] == key and h.feedback[0] == fb
    h.media_info["state"] = "paused"
    h.on_event("down", 5, 7, 20.0)
    assert h.feedback[0] == "play"
    c = h.render(20.1)  # feedback dims everything; progress line still drawn
    assert c.px[14][0] == (255, 255, 255)


def test_progress_interpolates_while_playing():
    h = Hub({})
    h.media_info = {"state": "playing", "pos": 0, "dur": 100, "t0": 0.0, "key": 1}
    bright = lambda t: sum(1 for p in h.render(t).px[14] if p == (255, 255, 255))
    assert bright(10.0) < bright(60.0)


def test_apps_tap_launches_right_tile():
    ran = []
    launcher.run = ran.append
    h = Hub({"apps": [{"name": str(i), "app": f"A{i}"} for i in range(9)]}); sync(h)
    h.page = APPS_PAGE
    for (r, c), want in (((0, 0), 0), ((4, 14), 2), ((7, 7), 4), ((14, 0), 6), ((12, 12), 8)):
        h.on_event("down", r, c, 50.0)
        assert ran[-1]["app"] == f"A{want}", (r, c, want)
    assert h.pressed[0] == 8


def test_call_hold_fires_once_and_release_rearms():
    h = Hub({}); sync(h); fired = []
    calls.hang_up = lambda extra=(): fired.append(1) or ["x"]
    h.page = CALL_PAGE
    h.on_event("down", 7, 7, 0.0)
    h.render(0.4); assert not fired
    h.render(0.9); h.render(1.0)
    assert len(fired) == 1
    assert h.render(2.0) is not None
    h.on_event("up", 7, 7, 2.0); h.on_event("down", 7, 7, 3.0); h.render(4.0)
    assert len(fired) == 2


def test_notification_flow_and_inbox():
    h = Hub({}); h.page = PLAY_PAGE
    n = Note("Messages", "com.apple.MobileSMS", "Sam", "lunch tomorrow?")
    h.notes.insert(0, n); h.show_note(n, now=0.0)
    arrive, ticker = h.render(0.2), h.render(2.0)
    assert arrive.px[7][1] != (0, 0, 0) and ticker.px[0][0] == (50, 210, 90)   # green flood, then green band
    assert h.overlay and (h.on_event("down", 3, 3, 3.0) or h.overlay is None)   # tap dismisses
    h.show_note(n, now=0.0); h.render(60.0); assert h.overlay is None            # ends by itself
    h.page = INBOX_PAGE
    assert n.unread and h.render(5.0).px[0][0] == (50, 210, 90)
    h.on_event("down", 0, 0, 10.0); assert h.overlay                              # tap replays
    h.on_event("mode", 0, 0, 11.0); assert not n.unread                           # leaving inbox marks read


def test_note_ticker_and_styles():
    from lightpad_hub import screens
    n = Note("Mail", "com.apple.mail", "Jo", "preview text", "Re: Thursday plan")
    assert n.ticker == "Jo - Re: Thursday plan"
    assert Note("Slack", "x", "", "hi").ticker == "Slack - hi"
    glyph, color, arrive = screens.notify_style("com.apple.mail", "Mail")
    assert color == (50, 100, 255) and arrive == 0.25
    g, c2, _ = screens.notify_style("com.foo.bar", "Foo")
    assert g[0] and len(c2) == 3


def test_all_screens_are_15x15():
    from lightpad_hub import screens
    from lightpad_hub.render import text_columns
    cols = text_columns("HELLO WORLD")
    for c in (screens.playing(None, 0.5), screens.playing(None, 0.5, "pause"), screens.apps([{"app": "x"}], []),
              *(screens.call(s, 0.5) for s in ("nocall", "incall", "hold", "done")),
              screens.notice("arrive", screens.BUBBLE, (1, 2, 3), 0.5),
              screens.notice("ticker", screens.PLANE, (1, 2, 3), 0.5, cols, 20),
              screens.inbox([]), *(screens.nav(p) for p in range(4))):
        assert len(c.px) == H and all(len(r) == W for r in c.px)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)


def test_new_notification_jumps_to_inbox():
    h = Hub({}); h.page = PLAY_PAGE
    h.auto_inbox()
    assert h.page == INBOX_PAGE
    h.page = CALL_PAGE; h.hold = 5.0           # mid hang-up hold: never hijack
    h.auto_inbox()
    assert h.page == CALL_PAGE
    h.hold = None; h.auto_inbox()
    assert h.page == INBOX_PAGE


def test_meeting_countdown_window_dismiss_and_now():
    h = Hub({}); t = 1000.0
    h.next_meeting = dict(id="a", title="Standup", start=t + 700)
    assert h.countdown_left(t) is None                       # more than 10 min away
    assert h.countdown_left(t + 150) == 550
    assert h.render(t + 150).px[13][0] != (0, 0, 0)          # countdown bar drawn on row 13
    h.on_event("down", 5, 5, t + 150)                        # tap dismisses
    assert h.countdown_left(t + 151) is None
    h.next_meeting = dict(id="b", title="Sync", start=t + 30)
    assert h.countdown_left(t) == 30
    assert h.countdown_left(t + 31) == -1 and h.countdown_left(t + 31 + 20) is None   # NOW shows 20 s
    from lightpad_hub import screens
    for rem in (600, 599, 301, 120, 61, 59, 5, 1, 0, -3):
        c = screens.countdown(rem, 600)
        assert len(c.px) == 15 and sum(1 for r in c.px for p in r if p != (0, 0, 0)) > 5

"""Hardware-free checks. Run: python3 -I tests/test_core.py (from the project root, with PYTHONPATH=.)"""
import random

from lightpad_hub.pad import decode_pixel, encode_pixel, quantize
from lightpad_hub.render import FONT, W, H, Canvas, draw_marquee, fit_image, text_columns


def test_wire_format_fits_midi_and_roundtrips():
    random.seed(1)
    for row in range(15):
        for col in range(15):
            rgb = tuple(random.randrange(256) for _ in range(3))
            q = quantize(rgb)
            ch, ctl, val = encode_pixel(row, col, q)
            assert 0 <= ch <= 14 and 0 <= ctl < 128 and 0 <= val < 128, (row, col, q, ctl, val)
            r, c, (R, G, B) = decode_pixel(ch, ctl, val)
            assert (r, c) == (row, col)
            # what the pad lights is within one quantization step of what we asked for
            assert abs(R - rgb[0]) <= 21 and abs(G - rgb[1]) <= 9 and abs(B - rgb[2]) <= 21
    # extremes
    assert decode_pixel(*encode_pixel(14, 14, quantize((255, 255, 255))))[2] == (252, 255, 252)
    assert encode_pixel(3, 4, quantize((0, 0, 0)))[1:] == (4 << 3, 0)  # black = (col bits, 0)


def test_font_is_well_formed():
    for ch, g in FONT.items():
        assert len(g) == 5, ch
        assert len({len(r) for r in g}) == 1, ch
        assert set("".join(g)) <= set("#."), ch
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        assert any("#" in r for r in FONT[ch]), ch


def test_text_and_marquee():
    c = Canvas()
    c.text("NONE", 0, 4, (1, 1, 1))  # exactly fills the 15 columns
    assert any(c.px[y][14] != (0, 0, 0) for y in range(15))
    cols = text_columns("HI")
    c2 = Canvas()
    draw_marquee(c2, cols, 15 + 1, 0, 0, 15, (9, 9, 9))  # first glyph column has just reached x=1? sanity: something drawn
    assert any(c2.px[y][x] != (0, 0, 0) for y in range(5) for x in range(15))
    c3 = Canvas()
    draw_marquee(c3, cols, 0, 0, 0, 15, (9, 9, 9))  # offset 0 = fully off-screen
    assert all(c3.px[y][x] == (0, 0, 0) for y in range(15) for x in range(15))


def test_fit_image():
    from PIL import Image

    im = Image.new("RGB", (300, 200), (200, 30, 30))
    grid = fit_image(im, 12)
    assert len(grid) == 12 and len(grid[0]) == 12
    r, g, b = grid[6][6]
    assert r > g and r > b


def test_canvas_bounds():
    c = Canvas()
    c.set(-1, 0, (1, 1, 1)); c.set(15, 0, (1, 1, 1)); c.set(0, 15, (1, 1, 1))
    c.disc(7, 5, 5, (255, 0, 0))
    assert len(c.px) == H and len(c.px[0]) == W


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)


def test_cider_source_preferred_and_controlled(monkeypatch):
    from lightpad_hub import media
    calls = []
    monkeypatch.setattr(media, "osa", lambda *a, **k: "")
    def fake(path, post=False, timeout=1.5):
        calls.append((path, post))
        if path == "now-playing":
            return {"status": "ok", "info": {"name": "Skin", "artistName": "Flume", "albumName": "Skin",
                    "durationInMillis": 240000, "currentPlaybackTime": 12.7,
                    "artwork": {"url": "https://x/{w}x{h}bb.jpg"}}}
        if path == "is-playing":
            return {"is_playing": True}
        return {}
    monkeypatch.setattr(media, "_cider", fake)
    i = media.now_playing()
    assert i["app"] == "Cider" and i["state"] == "playing" and i["dur"] == 240 and i["pos"] == 12
    assert i["art_url"] == "https://x/300x300bb.jpg"
    media.control("play", i); media.control("next", i); media.control("prev", i)
    assert calls[-3:] == [("playpause", True), ("next", True), ("previous", True)]
    monkeypatch.setattr(media, "_cider", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    assert media.now_playing() is None          # Cider off and nothing else running


def test_default_config_is_generic_and_has_no_secrets():
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "lightpad_hub" / "default_config.toml"
    cfg = tomllib.loads(p.read_text())
    assert len(cfg["apps"]) == 9
    assert not cfg["media"].get("cider_token")
    for item in cfg["apps"]:
        assert sum(k in item for k in ("app", "url", "shortcut", "cmd")) == 1


def test_find_config_falls_back_to_packaged_defaults(tmp_path, monkeypatch):
    from lightpad_hub import __main__ as m
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(m, "USER_CONFIG", tmp_path / "nope.toml")
    assert m.find_config() == m.DEFAULT_CONFIG
    assert m.load_config()["apps"]

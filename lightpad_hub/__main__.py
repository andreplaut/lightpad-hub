import argparse
import shutil
import sys
import time
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).with_name("default_config.toml")
USER_CONFIG = Path.home() / ".config/lightpad-hub/config.toml"


def find_config(path=None):
    """--config path, else ./config.toml, else ~/.config/lightpad-hub/config.toml, else the packaged defaults."""
    for p in ([Path(path)] if path else [Path("config.toml"), USER_CONFIG]):
        if p.exists():
            return p
    return None if path else DEFAULT_CONFIG


def load_config(path=None):
    try:
        import tomllib
    except ModuleNotFoundError:  # Python < 3.11
        import tomli as tomllib
    p = find_config(path)
    if p is None:
        sys.exit(f"config file not found: {path}")
    with open(p, "rb") as f:
        return tomllib.load(f)


def cmd_init(_cfg):
    if USER_CONFIG.exists():
        print(f"{USER_CONFIG} already exists; leaving it alone.")
        return
    USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(DEFAULT_CONFIG, USER_CONFIG)
    print(f"Wrote {USER_CONFIG}. Edit it to change your app tiles, Cider token and meeting countdown.")


def cmd_ports(_cfg):
    import mido
    print("MIDI inputs: ", mido.get_input_names())
    print("MIDI outputs:", mido.get_output_names())


def cmd_test(cfg):
    """Rainbow sweep on the pad; prints every touch. Run this first to prove the link works."""
    import colorsys

    from .pad import Pad
    from .render import Canvas

    pad = Pad(cfg.get("pad", {}).get("port_hint", "lightpad"))
    while not pad.connect():
        print("waiting for Lightpad...")
        time.sleep(2)
    t0 = time.time()
    last = None
    print("Rainbow running; touch the pad. Ctrl-C to quit.")
    while True:
        c = Canvas()
        for y in range(15):
            for x in range(15):
                h = ((x + y) / 30 + (time.time() - t0) * 0.2) % 1
                r, g, b = colorsys.hsv_to_rgb(h, 1, 1)
                c.set(x, y, (int(r * 255), int(g * 255), int(b * 255)))
        if last:
            c.set(last[1], last[0], (255, 255, 255))
        for kind, row, col in pad.poll_events():
            print(kind, "row", row, "col", col)
            if kind == "down":
                last = (row, col)
        pad.show(c)
        time.sleep(0.05)


def main():
    ap = argparse.ArgumentParser(prog="lightpad-hub")
    ap.add_argument("command", choices=["run", "test", "ports", "cider", "doctor", "init"], nargs="?", default="run")
    ap.add_argument("--config")
    args = ap.parse_args()
    cfg = load_config(args.config)
    try:
        if args.command == "ports":
            cmd_ports(cfg)
        elif args.command == "init":
            cmd_init(cfg)
        elif args.command == "doctor":
            from .doctor import run_doctor
            run_doctor(cfg, find_config(args.config))
        elif args.command == "cider":
            from . import media
            media.configure(cfg.get("media", {}))
            media.diagnose()
        elif args.command == "test":
            cmd_test(cfg)
        else:
            from .app import Hub
            Hub(cfg).run()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()

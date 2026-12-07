# Lightpad Hub

Turn a [ROLI Lightpad Block](https://roli.com) into a tiny Mac controller. The pad's 15x15 LED grid becomes a screen and the Mode button flips between pages:

![All screens at true 15x15 resolution](docs/screens.png)

| Page | What it does |
|---|---|
| **Now Playing** | Full-screen album art with a progress line. Tap left / middle / right for previous / play-pause / next. Works with **Cider**, **Music** and **Spotify** (media keys control anything else). |
| **Apps** | 3x3 launcher. Each tile opens an app, a URL, a macOS Shortcut or a shell command, and shows the app's real icon. |
| **Call** | Hold ~0.8 s to hang up: closes Google Meet tabs, leaves Zoom, quits FaceTime (plus apps you list). Red = call detected. |
| **Inbox** | Your five latest notifications. Tap one to replay it. |

Plus two automatic behaviours:

- **New notification** pulses in the app's colour, scrolls the sender and preview, then leaves you on the Inbox page.
- **Meeting countdown** takes over the pad 10 minutes before any event on your Mac calendars (big minutes, then seconds, then NOW). Tap or press Mode to dismiss.

> Unofficial hobby project. Not affiliated with or endorsed by ROLI, Apple, Cider, Spotify or any app it controls.
> macOS only. See [Status](#status) for what's been tested.

## Install

You need a Lightpad Block, a Mac, Python 3.9+, and [ROLI Dashboard](https://roli.com/products/software/dashboard).

1. **Load the pad program.** Copy `littlefoot/LightpadHub.littlefoot` into `~/Documents/ROLI/LittleFoot/`, open ROLI Dashboard, and choose *LightpadHub* for your Lightpad. Then quit Dashboard; only one app can use the pad at a time.
2. **Install the Mac side.**
   ```
   git clone https://github.com/andreplaut/lightpad-hub.git
   cd lightpad-hub
   python3 -m venv .venv && source .venv/bin/activate
   pip install -e .
   ```
3. **Create your config and check everything.**
   ```
   lightpad-hub init       # writes ~/.config/lightpad-hub/config.toml
   lightpad-hub doctor     # tells you exactly what's missing or needs a permission
   ```
4. **Run.** `lightpad-hub run`

Useful extras: `lightpad-hub ports` lists MIDI ports, `lightpad-hub test` draws a rainbow and prints every touch and Mode press, `lightpad-hub cider` debugs the Cider connection.

## Configure

`lightpad-hub init` copies [`lightpad_hub/default_config.toml`](lightpad_hub/default_config.toml); edit your copy. Your config is read from `./config.toml` first, then `~/.config/lightpad-hub/config.toml`.

- **`[[apps]]`**: up to nine tiles, each with exactly one of `app = "Name"`, `url = "..."`, `shortcut = "Shortcut name"` or `cmd = "..."`. Use the app's exact name from Finder > Applications.
- **`[media]`**: which players feed Now Playing, in priority order (a playing one always wins).
- **`[meetings]`**: countdown lead time, which calendars to watch, or turn it off.
- **`[calls]`**: extra apps to quit when you hang up.

### Cider
Turn on Cider's API (Cider > Settings > Connectivity > Manage). If Cider requires a token, create one there and set `cider_token` under `[media]`. The token goes in the `apptoken` header. **Keep your token out of git**: `config.toml` in the repo folder is gitignored for this reason.

## macOS permissions

`lightpad-hub doctor` checks these for you. Grant them to the terminal app you run it from.

| Permission | Needed for |
|---|---|
| Automation (prompted on first use) | reading Music / Spotify, closing Meet tabs, quitting call apps |
| Calendars | the meeting countdown |
| Full Disk Access | notification previews (read-only copy of the notification database) |
| Accessibility | media keys, on some setups |

## How it works

Littlefoot code runs *on the pad* and can't touch macOS, so the pad program is deliberately dumb: it draws the pixels the Mac sends over USB MIDI and reports which cell you touched and when Mode is pressed. All layout and logic live in Python, so changing a page never means reflashing the pad. The wire protocol is documented at the top of [`lightpad_hub/pad.py`](lightpad_hub/pad.py). Screens are pure functions (state in, 15x15 canvas out) in `lightpad_hub/screens.py`, which is why they're easy to test and to preview without hardware.

## Status

Developed and used daily on one setup (a Lightpad Block and an Apple Silicon MacBook). Treat these as **experimental** until more people confirm them:

- **Notification previews** read an undocumented macOS database that has moved between releases and needs Full Disk Access.
- **Call detection** (the red vs grey ring) is best-effort; the hold-to-hang-up works either way.
- **Telegram's glyph** assumes the bundle ID `ru.keepcoder.Telegram`. Other apps show their initial.
- Other Mac models, macOS versions and other ROLI blocks.
- **Artwork from browsers is not available**: macOS 15.4+ locked the system now-playing API. Cider, Music and Spotify give art; browsers still get play/pause/skip.
- "Hang up" leaves a call for you only; it never ends it for others.

Issues with the output of `lightpad-hub doctor` pasted in are the fastest to fix.

## Develop

```
pip install -e ".[dev]"
python -m pytest            # no hardware or macOS needed
python scripts/render_docs.py   # regenerates docs/screens.png
```

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.

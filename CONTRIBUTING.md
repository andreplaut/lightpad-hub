# Contributing

Small, focused pull requests are welcome. `python -m pytest` must pass; it runs on Linux and macOS because the logic is separated from hardware and macOS calls.

## Where things live

| To change... | Edit |
|---|---|
| What a screen looks like | `lightpad_hub/screens.py` (pure functions returning a 15x15 `Canvas`), then run `scripts/render_docs.py` |
| Page logic, taps, timing | `lightpad_hub/app.py` (`Hub.on_event` for input, `Hub.render` for output) |
| A new music source | `lightpad_hub/media.py`: return the same dict `now_playing()` does (app, state, title, artist, album, key, pos, dur, t0) and handle it in `artwork()` and `control()` |
| A notification's colour or glyph | `NOTIFY_STYLES` in `screens.py`, and the friendly name in `notifications.py` |
| Hang-up behaviour for another call app | `lightpad_hub/calls.py` |
| The pad program | `littlefoot/LightpadHub.littlefoot` (keep it dumb; no logic) |

## Ground rules

- No personal data in the repo: no tokens, no names, no config. Your own settings belong in the gitignored `config.toml`.
- Anything that touches macOS must fail soft: log a line and let the rest of the hub keep running.
- New behaviour gets a test in `tests/test_hub.py` that drives `Hub` with fake time (`now=` arguments) instead of sleeping.
- Add checks for new permissions or dependencies to `lightpad_hub/doctor.py`.

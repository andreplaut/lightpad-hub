"""Hang up video calls without clicking anything.

Strategy: leave by closing the Meet tab / quitting the call app. That drops *you* from the call
(it never ends it for everyone). Add more apps under [calls] in config.toml.
"""
from __future__ import annotations

import subprocess

from .media import osa

MEET_RE = r"meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}"

_CLOSE_TABS = """
if application "%APP%" is running then
  tell application "%APP%"
    set n to 0
    repeat with w in windows
      repeat with i from (count of tabs of w) to 1 by -1
        set u to ""
        try
          set u to URL of tab i of w
        end try
        if u contains "meet.google.com/" then
          set ok to do shell script "echo " & quoted form of u & " | grep -Eq '%RE%' && echo y || echo n"
          if ok is "y" then
            close tab i of w
            set n to n + 1
          end if
        end if
      end repeat
    end repeat
    return n as text
  end tell
end if
return "0"
"""


_COUNT_TABS = _CLOSE_TABS.replace("close tab i of w", "")


def in_call(extra_apps=()):
    """Best-effort: is there a call to hang up? Zoom meeting, FaceTime, a Meet tab, or a configured app."""
    if _running("CptHost"):
        return True
    if any(_running(a) for a in ("FaceTime", *extra_apps)):
        return True
    for browser in ("Google Chrome", "Safari", "Arc", "Brave Browser"):
        out = osa(_COUNT_TABS.replace("%APP%", browser).replace("%RE%", MEET_RE))
        if out.isdigit() and int(out) > 0:
            return True
    return False


def _running(proc):
    return subprocess.run(["pgrep", "-x", proc], capture_output=True).returncode == 0


def hang_up(extra_quit_apps=()):
    """Returns a list of strings describing what was done (empty = nothing found)."""
    done = []
    for browser in ("Google Chrome", "Safari", "Arc", "Brave Browser"):
        out = osa(_CLOSE_TABS.replace("%APP%", browser).replace("%RE%", MEET_RE))
        if out.isdigit() and int(out) > 0:
            done.append(f"closed {out} Meet tab(s) in {browser}")
    # CptHost only exists while Zoom is actually in a meeting.
    if _running("CptHost"):
        osa('tell application "zoom.us" to quit')
        done.append("left Zoom meeting")
    for app in ("FaceTime", *extra_quit_apps):
        if _running(app):
            osa(f'tell application "{app}" to quit')
            done.append(f"quit {app}")
    return done

"""Notification previews by reading macOS's notification database (read-only copy).

Needs Full Disk Access for whichever app runs this (Terminal/iTerm/your launcher). The database
location and schema are undocumented and have moved between macOS releases, so this is best-effort:
if it can't read anything, `error` explains why and the rest of the hub keeps working.
"""
from __future__ import annotations

import plistlib
import shutil
import sqlite3
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

NICE = {"com.apple.MobileSMS": "Messages", "com.apple.mail": "Mail", "com.tinyspeck.slackmacgap": "Slack",
        "com.apple.iCal": "Calendar", "us.zoom.xos": "Zoom", "com.apple.reminders": "Reminders",
        "ru.keepcoder.Telegram": "Telegram"}


@dataclass
class Note:
    app: str
    ident: str
    title: str
    body: str
    sub: str = ""
    unread: bool = True

    @property
    def ticker(self):
        """Sender first, then subtitle (Mail: the subject) or the preview."""
        return " - ".join(p for p in (self.title or self.app, self.sub or self.body) if p)


def _candidates():
    yield Path.home() / "Library/Group Containers/group.com.apple.usernoted/db2/db"
    try:
        d = subprocess.check_output(["getconf", "DARWIN_USER_DIR"], text=True).strip()
        yield Path(d) / "com.apple.notificationcenter/db2/db"
    except Exception:
        pass


class NotificationWatcher:
    def __init__(self):
        self.path = next((p for p in _candidates() if p.exists()), None)
        self.last = None
        self.error = None if self.path else "notification database not found"

    def poll(self):
        if not self.path:
            return []
        tmp = Path(tempfile.mkdtemp())
        try:
            for suffix in ("", "-wal", "-shm"):
                src = Path(str(self.path) + suffix)
                if src.exists():
                    shutil.copy(src, tmp / ("db" + suffix))
            con = sqlite3.connect(tmp / "db")
            try:
                if self.last is None:  # first look: remember where we are, don't replay history
                    self.last = con.execute("SELECT COALESCE(MAX(rec_id), 0) FROM record").fetchone()[0]
                    return []
                rows = con.execute(
                    "SELECT r.rec_id, a.identifier, r.data FROM record r LEFT JOIN app a ON r.app_id = a.app_id "
                    "WHERE r.rec_id > ? ORDER BY r.rec_id", (self.last,)).fetchall()
            finally:
                con.close()
            self.error = None
            notes = []
            for rec_id, ident, data in rows:
                self.last = max(self.last, rec_id)
                try:
                    req = plistlib.loads(data).get("req", {})
                except Exception:
                    continue
                ident = ident or ""
                app = NICE.get(ident, ident.split(".")[-1] if ident else "App")
                notes.append(Note(app, ident, str(req.get("titl") or ""), str(req.get("body") or ""),
                                  str(req.get("subt") or "")))
            return notes
        except PermissionError:
            self.error = "grant Full Disk Access to your terminal"
        except Exception as e:
            self.error = str(e)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return []

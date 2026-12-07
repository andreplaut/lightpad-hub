"""Next-meeting lookup from the macOS calendar (EventKit). Best-effort: returns None if not allowed."""
from __future__ import annotations

import threading
import time

_store = None
_ok = None          # None = not asked yet, True/False after the permission prompt


def _access():
    global _store, _ok
    if _ok is not None:
        return _ok
    try:
        from EventKit import EKEntityTypeEvent, EKEventStore
    except Exception as e:
        print(f"[meetings] EventKit not available ({e}); run: pip install pyobjc-framework-EventKit")
        _ok = False
        return False
    _store = EKEventStore.alloc().init()
    done = threading.Event()
    result = {}

    def cb(granted, err):
        result["ok"] = bool(granted)
        done.set()

    if hasattr(_store, "requestFullAccessToEventsWithCompletion_"):      # macOS 14+
        _store.requestFullAccessToEventsWithCompletion_(cb)
    else:
        _store.requestAccessToEntityType_completion_(EKEntityTypeEvent, cb)
    done.wait(120)
    _ok = result.get("ok", False)
    if not _ok:
        print("[meetings] Calendar access denied: System Settings > Privacy & Security > Calendars, allow Terminal.")
    return _ok


def next_meeting(within_secs=3600, calendars=None, now=None):
    """Earliest timed, non-declined, non-cancelled event starting within the window (or begun in the last minute).
    Returns dict(id, title, start) or None."""
    if not _access():
        return None
    from Foundation import NSDate

    now = now if now is not None else time.time()
    pred = _store.predicateForEventsWithStartDate_endDate_calendars_(
        NSDate.dateWithTimeIntervalSince1970_(now - 60), NSDate.dateWithTimeIntervalSince1970_(now + within_secs), None)
    best = None
    for ev in _store.eventsMatchingPredicate_(pred) or []:
        try:
            if ev.isAllDay() or ev.status() == 3:        # 3 = cancelled
                continue
            if calendars and str(ev.calendar().title()) not in calendars:
                continue
            declined = False
            for a in ev.attendees() or []:
                if a.isCurrentUser() and a.participantStatus() == 3:   # 3 = declined
                    declined = True
            if declined:
                continue
            start = ev.startDate().timeIntervalSince1970()
        except Exception:
            continue
        if start >= now - 60 and (best is None or start < best["start"]):
            best = dict(id=f"{ev.eventIdentifier()}@{int(start)}", title=str(ev.title() or ""), start=start)
    return best

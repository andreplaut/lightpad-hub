"""USB-MIDI link to the Lightpad running littlefoot/LightpadHub.littlefoot.

Wire protocol (kept deliberately tiny so the pad program stays dumb):

  host -> pad   CC on channel = row (0-14):  control = (col << 3) | R3,  value = (G4 << 3) | B3
                (one message sets one pixel; colour is 3-4-3 bit RGB)
  host -> pad   CC on channel 13, control 1: clear the whole display
  pad -> host   CC on channel 15: touch down, control = row, value = col
  pad -> host   CC on channel 14: touch up,   control = row, value = col
  pad -> host   CC on channel 13, control 1: "hello" (program just started, resend everything)
  pad -> host   CC on channel 13, control 2: hardware button pressed (value = button index)
"""
from __future__ import annotations

import queue
import time

from .render import H, W

CH_DOWN, CH_UP, CH_CMD = 15, 14, 13


def quantize(c):
    r, g, b = c
    return (round(r * 7 / 255), round(g * 15 / 255), round(b * 7 / 255))


def encode_pixel(row, col, q):
    """q is a quantized (r3, g4, b3) tuple. Returns (channel, control, value)."""
    r3, g4, b3 = q
    return row, (col << 3) | r3, (g4 << 3) | b3


def decode_pixel(channel, control, value):
    """Mirror of what the Littlefoot program does. Returns (row, col, (r, g, b))."""
    return channel, control >> 3, ((control & 7) * 36, (value >> 3) * 17, (value & 7) * 36)


class Pad:
    def __init__(self, port_hint="lightpad", log=print):
        self.hint = port_hint.lower()
        self.log = log
        self.out = None
        self.inp = None
        self.events = queue.Queue()
        self._sent = None
        self._last_full = 0.0
        self._need_full = True
        self._mido = None

    # -- connection -------------------------------------------------------
    def connect(self):
        if self.out and self.inp:
            return True
        try:
            import mido

            self._mido = mido
            outs = [n for n in mido.get_output_names() if self.hint in n.lower()]
            ins = [n for n in mido.get_input_names() if self.hint in n.lower()]
            if not outs or not ins:
                return False
            self.out = mido.open_output(outs[0])
            self.inp = mido.open_input(ins[0], callback=self._on_msg)
            self._need_full = True
            self._sent = None
            self.log(f"[pad] connected: {outs[0]}")
            return True
        except Exception as e:  # port busy, unplugged mid-open, etc.
            self.log(f"[pad] connect failed: {e}")
            self.close()
            return False

    def close(self):
        for p in (self.out, self.inp):
            try:
                if p:
                    p.close()
            except Exception:
                pass
        self.out = self.inp = None

    # -- input ------------------------------------------------------------
    def _on_msg(self, msg):
        if msg.type != "control_change":
            return
        if msg.channel == CH_DOWN:
            self.events.put(("down", msg.control, msg.value))
        elif msg.channel == CH_UP:
            self.events.put(("up", msg.control, msg.value))
        elif msg.channel == CH_CMD:
            if msg.control == 1:
                self._need_full = True
            elif msg.control == 2:       # Mode (hardware) button pressed
                self.events.put(("mode", 0, msg.value))

    def poll_events(self):
        out = []
        while True:
            try:
                out.append(self.events.get_nowait())
            except queue.Empty:
                return out

    # -- output -----------------------------------------------------------
    def show(self, canvas):
        """Send only the pixels that changed (everything every 5 s as a keep-alive)."""
        if not self.out:
            return
        now = time.time()
        full = self._need_full or now - self._last_full > 5
        quant = [[quantize(canvas.px[y][x]) for x in range(W)] for y in range(H)]
        try:
            n = 0
            for y in range(H):
                for x in range(W):
                    if full or self._sent is None or self._sent[y][x] != quant[y][x]:
                        ch, ctl, val = encode_pixel(y, x, quant[y][x])
                        self.out.send(self._mido.Message("control_change", channel=ch, control=ctl, value=val))
                        n += 1
                        if n % 24 == 0:
                            time.sleep(0.002)  # don't flood the pad's USB endpoint
            self._sent = quant
            if full:
                self._last_full = now
                self._need_full = False
        except Exception as e:
            self.log(f"[pad] send failed, will reconnect: {e}")
            self.close()

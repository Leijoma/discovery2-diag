#!/usr/bin/env python3
"""Read-only probe of the Webasto fuel-burning heater (Thermo Top Z, W-Bus). This is test T-28.

The Discovery 2's FBH is NOT on the shared K-line (pin 7). Its diagnostic wire, C0925 pin 2,
runs on its own red 0.5 mm² wire to **OBD pin 13** (circuit diagram 2000, diagnostic socket
C0040-13; Electrical Library 4.52: "connected to the diagnostic socket on a R wire"). It speaks
Webasto's **W-Bus**, not KWP2000, which is why the reference tool never read it:

  * 2400 baud, 8 data bits, EVEN parity, 1 stop; single wire, so every byte is echoed.
  * Wake-up: line low (break) for 50 ms, release, wait 50 ms.
  * Frame: header (sender<<4 | receiver; tester F, heater 4 → F4), length (bytes after
    the length byte, checksum included), command, data, XOR of all preceding bytes.
  * Reply: header 4F, command | 0x80, the index echoed. A NAK is command 7F.

Source: the W-Bus notes in libwbus / github.com/H4jen/webasto (webasto_wbus.txt, 2011), which
were worked out by observation on Thermo Top V units. Not an official spec; everything decoded
here is `kandidat` until it matches the car.

**Read only by construction.** Only identification (51), status/sensors (50), static data (53),
the error LIST and error DETAIL (56 01 / 56 02) and the CO2 read (57 01) can be sent. Heater on/
off, ventilation, boost, keep-alive (44), component tests (45), error erase (56 03), CO2 write
(57 03) and the unknown 38 are refused by `_guard`.

The KKL cable talks on its pin 7. To reach the heater, use an OBD breakout that connects the
cable's pin 7 to the CAR's pin 13 **only** (car pin 7 left open: never bridge the two lines),
plus ground (4/5) and +12 V (16). Ignition can be on or off; the heater control unit has a
permanent battery feed (C0926 pin 1).

    PYTHONPATH=src python3 tools/wbus_probe.py auto
    PYTHONPATH=src python3 tools/wbus_probe.py /dev/cu.usbserial-XXXX [--only ident|status|errors]

Writes logs/wbus_probe_<time>.txt with every frame in hex.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime

_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(_ROOT, "src"))

TESTER, HEATER = 0xF, 0x4
HDR_TX = (TESTER << 4) | HEATER          # F4
HDR_RX = (HEATER << 4) | TESTER          # 4F
BAUD = 2400

# (command, data) → allowed. Anything else is refused. 56/57 are only allowed with their read
# sub-index (56 03 erases the error memory, 57 03 writes the CO2 calibration).
_READ_CMDS = {0x50, 0x51, 0x53}
_READ_SUB = {0x56: {0x01, 0x02}, 0x57: {0x01}}

IDENT = [(0x0A, "W-Bus version"), (0x0B, "device name"), (0x0C, "W-Bus code (capabilities)"),
         (0x01, "device ID"), (0x02, "HW/SW version"), (0x03, "data set ID"),
         (0x04, "control unit date"), (0x05, "heater date"), (0x07, "customer ID"),
         (0x09, "serial number")]
STATUS = [(0x02, "status flags"), (0x03, "on/off bits"), (0x05, "measurements"),
          (0x06, "operating times"), (0x07, "operating state"), (0x12, "start counters"),
          (0x04, "fuel / max heat time")]


# ---- pure helpers (tested in tests/test_wbus_probe.py) -------------------------------- #
def _guard(cmd: int, data: bytes) -> None:
    if cmd in _READ_CMDS:
        return
    if cmd in _READ_SUB and data[:1] and data[0] in _READ_SUB[cmd]:
        return
    raise RuntimeError(f"wbus_probe refuses command {cmd:02X} {data.hex(' ')} (read-only tool)")


def frame(cmd: int, data: bytes = b"") -> bytes:
    """`F4 <len> <cmd> <data…> <xor>`; len counts cmd + data + checksum."""
    _guard(cmd, data)
    body = bytes([HDR_TX, len(data) + 2, cmd]) + data
    x = 0
    for b in body:
        x ^= b
    return body + bytes([x])


def strip_echo(burst: bytes, sent: bytes) -> bytes:
    """Drop our own frame from the front of what came back (single wire)."""
    i = burst.find(sent)
    return burst[i + len(sent):] if i >= 0 else burst


def parse_reply(raw: bytes, cmd: int) -> "tuple[str, bytes]":
    """Find a heater reply in `raw`. Returns (kind, payload):
    ('ack', data after the command byte), ('nak', b''), ('badsum', frame) or ('none', b'')."""
    i = raw.find(bytes([HDR_RX]))
    while i >= 0:
        if i + 2 <= len(raw):
            n = raw[i + 1]
            end = i + 2 + n
            if 2 <= n <= 60 and end <= len(raw):
                fr = raw[i:end]
                x = 0
                for b in fr[:-1]:
                    x ^= b
                if x == fr[-1]:
                    c = fr[2]
                    if c == (cmd | 0x80):
                        return "ack", fr[3:-1]
                    if c == 0x7F:
                        return "nak", fr[3:-1]
                else:
                    return "badsum", fr
        i = raw.find(bytes([HDR_RX]), i + 1)
    return "none", b""


def decode(cmd: int, index: int, d: bytes) -> str:
    """Human-readable decode of a few well-described replies (`d` starts with the echoed index).
    Field meanings come from the 2011 notes: kandidat."""
    p = d[1:]
    try:
        if cmd == 0x51 and index == 0x0A and p:
            return f"W-Bus {p[0] >> 4}.{p[0] & 0x0F}"
        if cmd == 0x51 and index == 0x0B:
            return "name " + repr(p.decode("ascii", "replace").strip())
        if cmd == 0x51 and index in (0x04, 0x05) and len(p) >= 3:
            return f"date {p[0]:02d}.{p[1]:02d}.20{p[2]:02d}"
        if cmd == 0x50 and index == 0x05 and len(p) >= 8:
            return (f"temp {p[0] - 50} °C, supply {int.from_bytes(p[1:3], 'big') / 1000:.2f} V, "
                    f"flame {p[3]}, power {int.from_bytes(p[4:6], 'big')} W, "
                    f"flame R {int.from_bytes(p[6:8], 'big')} mΩ")
        if cmd == 0x50 and index == 0x03 and p:
            names = ["comb. fan", "glow plug", "fuel pump", "circ. pump", "vehicle fan",
                     "nozzle heat", "flame"]
            on = [n for k, n in enumerate(names) if p[0] >> k & 1]
            return "on: " + (", ".join(on) or "nothing")
        if cmd == 0x50 and index == 0x06 and len(p) >= 8:
            return (f"working {int.from_bytes(p[0:2], 'big')} h {p[2]} min, operating "
                    f"{int.from_bytes(p[3:5], 'big')} h {p[5]} min, starts "
                    f"{int.from_bytes(p[6:8], 'big')}")
        if cmd == 0x50 and index == 0x07 and p:
            return f"state 0x{p[0]:02X}" + (" (off)" if p[0] == 0x04 else "")
        if cmd == 0x56 and index == 0x01:
            return "errors: " + (", ".join(f"0x{c:02X}×{n + 1}" for c, n in error_list(d)) or "none")
    except Exception:  # noqa: BLE001 — a decode is a hint, never a reason to stop
        pass
    return ""


def error_list(d: bytes) -> "list[tuple[int, int]]":
    """56 01 reply (index echoed first): count, then (code, count-1) pairs."""
    if len(d) < 2:
        return []
    n = d[1]
    pairs = d[2:2 + 2 * n]
    return [(pairs[k], pairs[k + 1]) for k in range(0, len(pairs) - 1, 2)]


# ---- I/O --------------------------------------------------------------------------------- #
class Probe:
    def __init__(self, port: str, log_path: str) -> None:
        import serial  # pyserial
        self.ser = serial.Serial(port, BAUD, bytesize=8, parity=serial.PARITY_EVEN, stopbits=1,
                                 timeout=0.1)
        self.log = open(log_path, "w", encoding="utf-8")
        self.results: "list[tuple[str, str]]" = []

    def say(self, msg: str = "") -> None:
        print(msg)
        self.log.write(msg + "\n")
        self.log.flush()

    def wake(self) -> None:
        self.ser.break_condition = True
        time.sleep(0.05)
        self.ser.break_condition = False
        time.sleep(0.05)
        self.ser.reset_input_buffer()

    def ask(self, cmd: int, data: bytes, label: str) -> "tuple[str, bytes]":
        fr = frame(cmd, data)
        self.ser.reset_input_buffer()
        self.ser.write(fr)
        self.ser.flush()
        raw, t0, last = b"", time.monotonic(), time.monotonic()
        while time.monotonic() - t0 < 1.5:
            c = self.ser.read(64)
            if c:
                raw += c
                last = time.monotonic()
            elif raw and time.monotonic() - last > 0.15:
                break
        rx = strip_echo(raw, fr)
        kind, payload = parse_reply(rx, cmd)
        hint = decode(cmd, data[0] if data else -1, payload) if kind == "ack" else ""
        self.say(f"  {label:<28} TX {fr.hex(' ')}  RX {rx.hex(' ') or '-'}  → {kind}"
                 + (f"  [{hint}]" if hint else ""))
        self.results.append((label, kind))
        time.sleep(0.1)
        return kind, payload

    def run(self, only: "str | None") -> None:
        self.wake()
        if only in (None, "ident"):
            self.say("\nidentification (51)")
            for idx, name in IDENT:
                self.ask(0x51, bytes([idx]), f"51 {idx:02X} {name}")
        if only in (None, "status"):
            self.say("\nstatus / sensors (50, 53)")
            for idx, name in STATUS:
                self.ask(0x50, bytes([idx]), f"50 {idx:02X} {name}")
            self.ask(0x53, bytes([0x02]), "53 02 static data")
        if only in (None, "errors"):
            self.say("\nerror memory (56, read only)")
            kind, d = self.ask(0x56, bytes([0x01]), "56 01 error list")
            if kind == "ack":
                for code, _ in error_list(d):
                    self.ask(0x56, bytes([0x02, code]), f"56 02 {code:02X} error detail")


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only Webasto W-Bus probe (T-28)")
    ap.add_argument("port", help="serial device, or 'auto'")
    ap.add_argument("--only", choices=["ident", "status", "errors"])
    a = ap.parse_args()
    from d2diag.ports import resolve_serial_port
    port = resolve_serial_port(a.port)
    os.makedirs(os.path.join(_ROOT, "logs"), exist_ok=True)
    path = os.path.join(_ROOT, "logs", f"wbus_probe_{datetime.now():%Y%m%d-%H%M%S}.txt")
    p = Probe(port, path)
    p.say(f"wbus_probe  port={port}  {datetime.now():%Y-%m-%d %H:%M:%S}  (2400 8E1, OBD pin 13)")
    try:
        p.run(a.only)
    finally:
        acks = sum(1 for _, k in p.results if k == "ack")
        p.say(f"\nRESULT: {acks}/{len(p.results)} requests answered. Log: {path}")
        p.ser.close()
        p.log.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

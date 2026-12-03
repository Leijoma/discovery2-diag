"""Generic OBD-II over ISO 9141-2 (5-baud init at 0x33), read only.

Why this exists: the Discovery 2 V8's Bosch Motronic M5.2.1 answers generic OBD over
ISO 9141-2 and nothing else we have tried. Proven on a tester's D2 V8, 2026-12-03 (T-26 in
references/test_plan.md):

  * 5-baud init at 0x33 → ``55 08 08`` (ISO 9141-2 key bytes); KWP2000 fast init (functional
    0x33, physical 0x10/0x11/0x12/0x01) stays silent, even with a valid 25 ms pulse.
  * Request ``68 6A F1 <mode> <pid…> <cs>``; every answering ECU replies with its own frame
    ``48 6B <ecu> <mode+0x40> <pid…> <data…> <cs>`` (cs = sum mod 256). Two sources answer on
    that car: **0x12, the engine ECU**, and 0x18 (the gearbox's OBD address, rpm/speed/load/TPS).
  * The link stays up while the tester talks at least every P3max = 5 s.

ISO 9141 frames carry no length, so a burst with several replies is split on the ``48 6B``
header and each piece is checked against its checksum (:func:`split_replies`).

Read only by construction: :meth:`Iso9141Obd.request` refuses every mode except 01, 02, 03,
06, 07 and 09. Mode 04 (clear DTCs, MIL off) can never be sent from here.
"""
from __future__ import annotations

import time

OBD_FUNCTIONAL = 0x33
TESTER = 0xF1
ECU_ENGINE = 0x12                 # the M5.2.1 on the tester's D2 V8 (01 00 bitmap, 2026-12-03)
ISO9141_KEYBYTES = {(0x08, 0x08), (0x94, 0x94)}
_READ_MODES = {0x01, 0x02, 0x03, 0x06, 0x07, 0x09}
_HDR = b"\x48\x6b"


class Iso9141Error(RuntimeError):
    pass


def _cs(b: bytes) -> int:
    return sum(b) & 0xFF


def obd_frame(data: bytes) -> bytes:
    """ISO 9141-2 OBD request ``68 6A F1 <data> <cs>`` (header fixed by ISO 15031-5)."""
    if not data or data[0] not in _READ_MODES:
        raise Iso9141Error(f"refusing OBD mode {data[:1].hex() or '-'} (read-only client)")
    body = bytes([0x68, 0x6A, TESTER]) + bytes(data)
    return body + bytes([_cs(body)])


def split_replies(burst: bytes) -> "dict[int, bytes]":
    """``{ecu: payload}`` from a reply burst; payload = bytes after the header, before the cs
    (starts with mode+0x40). A piece whose checksum fails is extended to the next header
    before giving up, in case the data itself contains ``48 6B``."""
    starts = []
    i = burst.find(_HDR)
    while i >= 0:
        starts.append(i)
        i = burst.find(_HDR, i + 1)
    out: "dict[int, bytes]" = {}
    k = 0
    while k < len(starts):
        s = starts[k]
        for j in range(k + 1, len(starts) + 1):
            end = starts[j] if j < len(starts) else len(burst)
            piece = burst[s:end]
            if len(piece) >= 5 and _cs(piece[:-1]) == piece[-1]:
                out.setdefault(piece[2], piece[3:-1])
                k = j - 1
                break
        k += 1
    return out


def decode_dtcs(payload: bytes) -> "list[str]":
    """Mode 03/07 reply payload (``43``/``47`` then 2-byte DTCs, zero-padded) → ``P0301``…"""
    out = []
    body = payload[1:]
    for i in range(0, len(body) - 1, 2):
        a, b = body[i], body[i + 1]
        if a == 0 and b == 0:
            continue
        out.append("PCBU"[a >> 6] + f"{(a >> 4) & 3}{a & 0xF:X}{b:02X}")
    return out


class Iso9141Obd:
    """One ISO 9141-2 OBD link over a transport that offers ``slow_init`` (SerialTransport)."""

    def __init__(self, transport, p4: float = 0.005, p3: float = 0.06) -> None:
        self._t = transport
        self.p4 = p4                     # inter-byte gap when sending (ISO 9141: 5–20 ms)
        self.p3 = p3                     # wait after a reply burst before the next request
        self.reply_timeout = 1.0         # give up on a request after this long without a reply
        self.keybytes: "tuple[int, int] | None" = None
        self.last_tx = 0.0

    def open(self) -> None:
        self._t.open()                   # SerialTransport.open() is a no-op when already open

    def close(self) -> None:
        try:
            self._t.close()
        except Exception:  # noqa: BLE001
            pass

    def connect(self) -> "tuple[int, int]":
        """5-baud init at 0x33 (~2.5 s). Raises unless the key bytes say ISO 9141-2."""
        raw = self._t.slow_init(OBD_FUNCTIONAL)
        kw = self._t.parse_slow_init(raw)
        if kw is None:
            raise Iso9141Error(f"no 0x55 sync from 0x33 (raw {raw.hex(' ') or '-'})")
        if kw not in ISO9141_KEYBYTES:
            raise Iso9141Error(f"key bytes {kw[0]:02X} {kw[1]:02X} are not ISO 9141-2")
        self.keybytes = kw
        time.sleep(self.p3)
        self.last_tx = time.monotonic()
        return kw

    def _burst(self, frame: bytes, gap: float = 0.12) -> bytes:
        self._t.reset_input_buffer()
        for b in frame:
            self._t.send(bytes([b]))
            if self.p4:
                time.sleep(self.p4)
        self.last_tx = time.monotonic()
        buf = bytearray()
        start = time.monotonic()
        while time.monotonic() - start < self.reply_timeout:
            chunk = self._t.receive(64, timeout=gap)
            if chunk:
                buf += chunk
            elif len(buf) > len(frame):
                break
        i = bytes(buf).find(frame)
        return bytes(buf[i + len(frame):]) if i >= 0 else bytes(buf)

    def request(self, data: bytes) -> "dict[int, bytes]":
        """Send one OBD request, return ``{ecu: payload}`` of the positive replies."""
        frame = obd_frame(data)
        replies = split_replies(self._burst(frame))
        time.sleep(self.p3)
        want = (data[0] + 0x40) & 0xFF
        return {ecu: p for ecu, p in replies.items() if p[:1] == bytes([want])}

    def pid(self, pid: int, ecu: int = ECU_ENGINE) -> "bytes | None":
        """Mode 01 data bytes for one PID from ``ecu`` (after ``41 <pid>``), or None."""
        p = self.request(bytes([0x01, pid])).get(ecu)
        if p is None or len(p) < 2 or p[1] != pid:
            return None
        return p[2:]

    def dtcs(self, mode: int, ecu: int = ECU_ENGINE) -> "list[str] | None":
        """Stored (03) or pending (07) DTCs from ``ecu``. None = no reply, which the M5.2.1
        does when it holds no codes (03/07 silent, 2026-12-03)."""
        p = self.request(bytes([mode])).get(ecu)
        return None if p is None else decode_dtcs(p)

"""Generic OBD over ISO 9141-2 (the D2 V8's path) and the dashboard's V8 source.

Reply bytes are verbatim from the tester's D2 V8 logs, 2026-12-03 (T-26)."""
import pytest

from d2diag.obd import Iso9141Error, Iso9141Obd, decode_dtcs, obd_frame, split_replies


def _hx(s: str) -> bytes:
    return bytes.fromhex(s.replace(" ", ""))


def _reply(ecu: int, payload: bytes) -> bytes:
    body = bytes([0x48, 0x6B, ecu]) + payload
    return body + bytes([sum(body) & 0xFF])


def test_obd_frame_and_read_only_guard():
    assert obd_frame(b"\x01\x00") == _hx("68 6a f1 01 00 c4")
    with pytest.raises(Iso9141Error):
        obd_frame(b"\x04")                     # clear DTCs / MIL off: never
    with pytest.raises(Iso9141Error):
        obd_frame(b"\x08\x01")                 # on-board system control: never


def test_split_replies_two_ecus_from_the_car():
    burst = _hx("48 6b 18 41 00 90 18 80 00 34 48 6b 12 41 00 bf 9f b9 80 9d")
    r = split_replies(burst)
    assert r == {0x18: _hx("41 00 90 18 80 00"), 0x12: _hx("41 00 bf 9f b9 80")}


def test_split_replies_keeps_payload_containing_the_header_bytes():
    # Data that happens to contain 48 6B must not cut the frame short.
    frame = _reply(0x12, _hx("41 0c 48 6b"))
    assert split_replies(frame + _reply(0x18, _hx("41 0c 0b 78"))) == {
        0x12: _hx("41 0c 48 6b"), 0x18: _hx("41 0c 0b 78")}


def test_decode_dtcs():
    assert decode_dtcs(_hx("43 00 00 00 00 00 00")) == []
    assert decode_dtcs(_hx("43 01 33 03 00 00 00")) == ["P0133", "P0300"]
    assert decode_dtcs(_hx("47 c1 23 00 00 00 00")) == ["U0123"]


class _FakeObdBus:
    """Half-duplex ISO 9141 bus: echoes the request, then the canned replies (real V8 bytes)."""

    def __init__(self, replies: "dict[bytes, bytes]", keybytes: bytes = b"\x55\x08\x08") -> None:
        self.replies = replies
        self.keybytes = keybytes
        self.sent = bytearray()
        self.rx = bytearray()
        self.opened = 0

    def open(self):
        self.opened += 1

    def close(self):
        pass

    def slow_init(self, address):
        assert address == 0x33
        return self.keybytes + b"\xf7\xcc"

    @staticmethod
    def parse_slow_init(raw):
        return (raw[1], raw[2]) if len(raw) >= 3 and raw[0] == 0x55 else None

    def reset_input_buffer(self):
        self.rx.clear()

    def send(self, data):
        self.sent += data
        self.rx += data                                   # echo
        if len(self.sent) >= 5 and (sum(self.sent[:-1]) & 0xFF) == self.sent[-1]:
            req = bytes(self.sent[3:-1])
            self.rx += self.replies.get(req, b"")
            self.sent.clear()
        return len(data)

    def receive(self, size=1, timeout=None):
        out = bytes(self.rx[:size])
        del self.rx[:size]
        return out


# Engine idling, 2026-12-03 21:08: rpm 740 (0x12) / 734 (0x18), coolant 64 °C, MAF 6.59 g/s.
_IDLE = {
    b"\x01\x0c": _hx("48 6b 12 41 0c 0b 90 ad 48 6b 18 41 0c 0b 78 9b"),
    b"\x01\x05": _hx("48 6b 12 41 05 68 73"),
    b"\x01\x10": _hx("48 6b 12 41 10 02 93 ab"),
    b"\x01\x01": _hx("48 6b 18 41 01 00 04 00 00 11 48 6b 12 41 01 00 07 65 88 fb"),
    # 03 / 07 stay silent with no codes on that car.
}


def _obd(replies, **kw):
    o = Iso9141Obd(_FakeObdBus(replies, **kw), p4=0, p3=0)
    o.reply_timeout = 0.02
    o.open()
    return o


def test_connect_and_read_pids_from_engine_ecu():
    o = _obd(_IDLE)
    assert o.connect() == (0x08, 0x08)
    assert o.pid(0x0C) == _hx("0b 90")                 # 0x12's answer, not 0x18's
    assert o.pid(0x0C, ecu=0x18) == _hx("0b 78")
    assert o.pid(0x05) == _hx("68")
    assert o.pid(0x0D) is None                         # nothing canned → no reply
    assert o.dtcs(0x03) is None                        # silent = no codes on the M5.2.1


def test_connect_rejects_kwp_keybytes():
    o = _obd(_IDLE, keybytes=b"\x55\xe9\x8f")
    with pytest.raises(Iso9141Error):
        o.connect()


def test_v8_source_decodes_idle_values(monkeypatch):
    from d2diag.web import sources as src

    o = _obd(_IDLE)
    o.connect()
    s = src.V8DataSource("loop://")
    monkeypatch.setattr(s, "_connect", lambda: o)
    snap = s.poll()
    assert snap["status"] == "connected" and snap["source"] == "v8"
    sig = snap["signals"]
    assert sig["rpm"]["v"] == 740 and sig["rpm"]["c"] == "belagt" and sig["rpm"]["u"] == "rpm"
    assert sig["coolant_temp"]["v"] == 64
    assert sig["maf"]["v"] == 6.59
    assert sig["mil"]["v"] == 0.0                      # 01 01 byte A = 00 with the engine running
    assert snap["faults"] == []


def test_v8_source_reports_stored_codes_and_never_clears(monkeypatch):
    from d2diag.web import sources as src

    replies = dict(_IDLE)
    replies[b"\x01\x01"] = _reply(0x12, _hx("41 01 81 07 65 88"))   # MIL on, 1 code
    replies[b"\x03"] = _reply(0x12, _hx("43 03 00 00 00 00 00"))      # P0300
    o = _obd(replies)
    o.connect()
    s = src.V8DataSource("loop://")
    monkeypatch.setattr(s, "_connect", lambda: o)
    snap = s.poll()
    assert snap["faults"] == ["P0300: Random/Multiple Cylinder Misfire Detected (Current)"]
    assert snap["signals"]["mil"]["v"] == 1.0
    assert s.command("clear_faults")["ok"] is False


def test_v8_source_errors_cleanly_without_a_cable(monkeypatch):
    from d2diag.web import sources as src

    s = src.V8DataSource("auto")

    def boom():
        raise OSError("no adapter")
    monkeypatch.setattr(s, "_connect", boom)
    snap = s.poll()
    assert snap["status"] == "error" and "no adapter" in snap["error"]


def test_mock_v8_source_and_store_fields():
    from d2diag.signals import load_signals
    from d2diag.web import MockV8DataSource

    snap = MockV8DataSource().poll()
    assert snap["source"] == "v8" and 700 < snap["signals"]["rpm"]["v"] < 780
    names = {s.name for s in load_signals("v8")}
    assert {"rpm", "coolant_temp", "maf", "speed", "stft_b1", "o2_b2s2"} <= names


def test_v8_dtc_dictionary_has_both_languages():
    from d2diag.obd.dtc import describe, markdown, v8_dtcs

    d = v8_dtcs()
    assert len(d) == 197 and sum(r["confidence"] == "belagt" for r in d.values()) == 165
    assert all(r["en"] and r["sv"] for r in d.values())
    assert all(v["en"] and v["sv"] for r in d.values() for v in r.get("variants") or [])
    assert describe("P1590") == "ABS Rough Road Signal Circuit Malfunction"
    assert describe("P0302", "sv") == "Misständning cylinder 2"
    assert describe("P9999") is None
    assert "| P1300 | belagt | Y | C |" in markdown()
    assert d["P1171"]["note_sv"] and d["P0703"].get("module") == "tcm"


def test_v8_unknown_code_is_still_shown():
    from d2diag.web.sources import _v8_faults
    assert _v8_faults(["P1234"], [], False) == ["P1234: not in Land Rover M5.2.1 code table (stored)"]


def test_mode03_reply_from_second_v8():
    # GitHub issue #3, a second D2 V8, 2026-11-26: the first real stored-code reply (P1590).
    o = _obd({b"\x03": _hx("48 6b 12 43 15 90 00 00 00 00 ad")})
    o.connect()
    assert o.dtcs(0x03) == ["P1590"]
    assert o.dtcs(0x03, ecu=0x18) is None


def test_two_stored_codes_and_freeze_frame_from_second_v8():
    # Issue #3, the same car, 2026-12-07: MIL on with 2 codes, P1590 + P0304, and a freeze
    # frame stored for P0304 (02 02 00 → 03 04).
    o = _obd({b"\x03": _hx("48 6b 12 43 15 90 03 04 00 00 b4"),
              b"\x01\x01": _hx("48 6b 12 41 01 82 07 6d 00 fd 48 6b 18 41 01 00 04 00 00 11")})
    o.connect()
    assert o.dtcs(0x03) == ["P1590", "P0304"]
    assert o.pid(0x01) == _hx("82 07 6d 00")           # bit 7 MIL on, count 2

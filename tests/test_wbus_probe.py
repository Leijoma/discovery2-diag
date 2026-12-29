"""tools/wbus_probe.py pure helpers, checked against the example frames in the W-Bus notes."""
import importlib.util
import os

import pytest

_spec = importlib.util.spec_from_file_location(
    "wbus_probe", os.path.join(os.path.dirname(__file__), "..", "tools", "wbus_probe.py"))
w = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(w)

H = bytes.fromhex


@pytest.mark.parametrize("cmd,data,expect", [
    (0x51, b"\x0a", "f4 03 51 0a ac"),
    (0x51, b"\x0b", "f4 03 51 0b ad"),
    (0x50, b"\x0f", "f4 03 50 0f a8"),
    (0x56, b"\x01", "f4 03 56 01 a0"),
    (0x56, b"\x02\x98", "f4 04 56 02 98 3c"),
    (0x53, b"\x02", "f4 03 53 02 a6"),
])
def test_frame_matches_documented_examples(cmd, data, expect):
    assert w.frame(cmd, data) == H(expect)


@pytest.mark.parametrize("cmd,data", [
    (0x10, b""), (0x20, b"\x3b"), (0x21, b"\x3b"), (0x22, b"\x3b"), (0x23, b"\x3b"),
    (0x24, b""), (0x25, b""), (0x44, b"\x21\x00"), (0x45, b"\x02\x05\x00\x00"),
    (0x56, b"\x03"), (0x57, b"\x03\x10"), (0x38, b""),
])
def test_guard_refuses_everything_that_acts_or_erases(cmd, data):
    with pytest.raises(RuntimeError):
        w.frame(cmd, data)


def test_parse_reply_ack_after_echo():
    sent = w.frame(0x51, b"\x0a")
    raw = sent + H("4f 04 d1 0a 33 a3")
    kind, payload = w.parse_reply(w.strip_echo(raw, sent), 0x51)
    assert kind == "ack" and payload == H("0a 33")
    assert w.decode(0x51, 0x0A, payload) == "W-Bus 3.3"


def test_parse_reply_device_name():
    kind, payload = w.parse_reply(H("4f 0b d1 0b 50 51 33 35 20 53 48 20 82"), 0x51)
    assert kind == "ack" and "PQ35 SH" in w.decode(0x51, 0x0B, payload)


def test_parse_reply_nak_and_bad_checksum_and_silence():
    assert w.parse_reply(H("4f 04 7f 21 33 26"), 0x21)[0] == "nak"
    assert w.parse_reply(H("4f 04 d1 0a 33 00"), 0x51)[0] == "badsum"
    assert w.parse_reply(b"", 0x51) == ("none", b"")


def test_error_list_decode():
    kind, payload = w.parse_reply(H("4f 0a d6 01 03 98 00 88 00 90 00 11"), 0x56)
    assert kind == "ack"
    assert w.error_list(payload) == [(0x98, 0), (0x88, 0), (0x90, 0)]
    assert "0x98×1" in w.decode(0x56, 0x01, payload)


def test_measurements_decode():
    # temp 70 → 20 °C, 12.80 V, no flame, 0 W
    d = bytes([0x05, 70]) + (12800).to_bytes(2, "big") + bytes([0, 0, 0, 0, 0])
    assert w.decode(0x50, 0x05, d).startswith("temp 20 °C, supply 12.80 V")

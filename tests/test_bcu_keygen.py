"""BCU seed→key candidate (D2Lens model, T-32) and Bcu.unlock — no hardware."""
from d2diag.bcu import BCU_ADDRESS, Bcu
from d2diag.bcu.keygen import bcu_key, key_to_wire, seed_from_wire
from d2diag.kline import KLine, encode
from d2diag.kwp2000 import KWP2000
from tests.fakes import FakeKLineEcu


def _f(d):
    return encode(d, addressed=False)


def test_published_vectors():
    # Worked example and validation vector from D2Lens docs/BCU_SEED_KEY.md / VALIDATION.md.
    assert bcu_key(0x892B) == 0x0E79
    assert bcu_key(0x1B42) == 0x04C1


def test_special_cases_and_zero_n():
    assert bcu_key(0x6BBE) == bcu_key(0x6BBF) == 0xFFFF
    assert bcu_key(0xFFBF) == bcu_key(0xFFFF) == 0xCCF5
    assert bcu_key(0x0000) == 0xAA77              # n = 0: no accumulations, no correction


def test_wire_byte_order():
    assert seed_from_wire(b"\x89\x2b") == 0x892B
    assert seed_from_wire(b"\x2b\x89", swap=True) == 0x892B
    assert key_to_wire(0x0E79) == b"\x0e\x79"
    assert key_to_wire(0x0E79, swap=True) == b"\x79\x0e"


def _bcu(responses):
    ecu = FakeKLineEcu(responses)
    return ecu, Bcu(KWP2000(KLine(ecu, target=BCU_ADDRESS, timeout=0.05), tolerant=True))


def test_unlock_sends_the_model_key_and_reports_success():
    ecu, bcu = _bcu({_f(b"\x27\x01"): _f(b"\x67\x01\x89\x2b"),
                     _f(b"\x27\x02\x0e\x79"): _f(b"\x67\x02")})
    with bcu:
        r = bcu.unlock()
    assert r == {"seed": b"\x89\x2b", "key": b"\x0e\x79", "swap": False, "key_swap": False,
                 "ok": True, "nrc": None}


def test_unlock_swapped_order():
    ecu, bcu = _bcu({_f(b"\x27\x01"): _f(b"\x67\x01\x2b\x89"),
                     _f(b"\x27\x02\x79\x0e"): _f(b"\x67\x02")})
    with bcu:
        r = bcu.unlock(swap=True)
    assert r["ok"] and r["key"] == b"\x79\x0e"


def test_unlock_rejected_returns_the_nrc_and_does_not_retry():
    ecu, bcu = _bcu({_f(b"\x27\x01"): _f(b"\x67\x01\x89\x2b"),
                     _f(b"\x27\x02\x0e\x79"): _f(b"\x7f\x27\x35")})
    with bcu:
        r = bcu.unlock()
    assert r["ok"] is False and r["nrc"] == 0x35
    assert sum(1 for s in ecu.sent if s[1:2] == b"\x27") == 2   # one seed request, one key


def test_unlock_mixed_order_seed_high_first_key_low_first():
    # 0x892B → 0x0E79; mixed sends the key as 79 0E while reading the seed as 89 2B.
    ecu, bcu = _bcu({_f(b"\x27\x01"): _f(b"\x67\x01\x89\x2b"),
                     _f(b"\x27\x02\x79\x0e"): _f(b"\x67\x02")})
    with bcu:
        r = bcu.unlock(swap=False, key_swap=True)
    assert r["ok"] and r["key"] == b"\x79\x0e" and r["key_swap"] is True

"""Pure helpers of tools/bcu_car_test.py and tools/node_check.py (no car, no network)."""
import importlib.util
import os

_TOOLS = os.path.join(os.path.dirname(__file__), "..", "tools")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(_TOOLS, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bt = _load("bcu_car_test")
nc = _load("node_check")


def test_snapshot_marks_self_changing_lid_unstable():
    rec = bt.snapshot_record("ign on", "key on", {"d8": b"\x00\x10", "d9": b"\x05"},
                             {"d8": b"\x00\x10", "d9": b"\x06"})
    assert rec["lids"]["d8"] == {"hex": "00 10", "stable": True}
    assert rec["lids"]["d9"]["stable"] is False


def test_snapshot_lid_missing_in_one_pass():
    rec = bt.snapshot_record("x", "", {"d8": b"\x01"}, {})
    assert rec["lids"]["d8"] == {"hex": "01", "stable": False}


def test_diff_lists_exact_bits():
    a = bt.snapshot_record("A", "", {"d8": b"\x00\x10"}, {"d8": b"\x00\x10"})
    b = bt.snapshot_record("B", "", {"d8": b"\x00\x30"}, {"d8": b"\x00\x30"})
    assert bt.diff_snapshots(a, b) == ["21 D8 b1.5  0→1"]


def test_diff_flags_unstable_and_missing():
    a = bt.snapshot_record("A", "", {"d9": b"\x01", "da": b"\x00"}, {"d9": b"\x02", "da": b"\x00"})
    b = bt.snapshot_record("B", "", {"d9": b"\x03"}, {"d9": b"\x03"})
    out = bt.diff_snapshots(a, b)
    assert "21 DA  answers in only one snapshot" in out
    assert all("unstable" in line for line in out if line.startswith("21 D9"))


def test_diff_identical_is_empty():
    a = bt.snapshot_record("A", "", {"d8": b"\xff"}, {"d8": b"\xff"})
    assert bt.diff_snapshots(a, a) == []


def test_node_verdicts_flag_muted_and_old_firmware():
    status = {"ssid": "Discopi", "rssi": -60, "wg": 1, "last_post": 204, "spill": 0,
              "spill_dropped": 0, "uptime_s": 100, "estab_fails": 0}
    data = {"logging": 0, "bridge": 0, "demo": 0, "session": 0, "age_ms": 0, "ign_cycle": 0}
    rows = {item: v for item, _, v in nc.verdicts(status, data)}
    assert rows["logging (not muted)"] == "WARN"
    assert rows["WireGuard"] == "OK"
    assert [val for item, val, _ in nc.verdicts(status, data)
            if item == "aux firmware"] == ["absent (older firmware)"]


def test_snapshot_keeps_all_four_data_bytes():
    # The KWP layer already trims the checksum; the snapshot must not drop a data byte.
    rec = bt.snapshot_record("x", "", {"c0": b"\x01\x00\x00\x7f"}, {"c0": b"\x01\x00\x00\x7f"})
    assert rec["lids"]["c0"]["hex"] == "01 00 00 7f"


def test_echo_lids_flags_reply_equal_to_previous():
    reads = {"20": b"\x01\x11", "21": b"\x00\x01", "d8": b"\x00\x01", "c3": b"\xe1\x00",
             "d9": b"\xe1\x00"}
    assert bt.echo_lids(["20", "21", "d8", "c3", "d9"], reads) == ["d8", "d9"]


def test_unlock_next_decides_the_second_attempt():
    assert bt.unlock_next({"ok": True}) == "done"
    assert bt.unlock_next({"ok": False, "nrc": 0x35, "swap": False}) == "swap"
    assert bt.unlock_next({"ok": False, "nrc": 0x35, "swap": True}) == "end"   # both orders tried
    assert bt.unlock_next({"ok": False, "nrc": 0x36, "swap": False}) == "stop"
    assert bt.unlock_next({"ok": False, "nrc": 0x37, "swap": False}) == "stop"
    assert bt.unlock_next({"ok": False, "nrc": None, "swap": False}) == "end"


def test_unlock_probe_never_reads_the_eka_lid():
    assert 0xCC not in bt.UNLOCK_PROBE


def test_unlock_d2lens_order_identifies_and_keeps_alive_before_the_seed():
    from d2diag.bcu import BCU_ADDRESS, Bcu
    from d2diag.kline import KLine, encode
    from d2diag.kwp2000 import KWP2000
    from tests.fakes import FakeKLineEcu

    f = lambda d: encode(d, addressed=False)  # noqa: E731
    ecu = FakeKLineEcu({f(b"\x1a\x80"): f(b"\x5a\x80\x11\x99\x07\x01"),
                        f(b"\x3e\x01"): f(b"\x7e"),
                        f(b"\x27\x01"): f(b"\x67\x01\x89\x2b"),
                        f(b"\x27\x02\x0e\x79"): f(b"\x7f\x27\x83")})

    class _Run:
        said = []
        def say(self, m=""): self.said.append(m)
        def bcu(self): return Bcu(KWP2000(KLine(ecu, target=BCU_ADDRESS, timeout=0.05), tolerant=True))
        def timed(self, what, fn):
            try:
                return fn(), 0.0
            except Exception:  # noqa: BLE001
                return None, None

    bt.do_unlock(_Run(), swap_first=False, d2lens=True, sleep=lambda *_: None)
    sids = [s[1] for s in ecu.sent if len(s) > 1 and s[1] in (0x1A, 0x3E, 0x27, 0x21)]
    assert sids[:5] == [0x1A, 0x3E, 0x3E, 0x3E, 0x27]       # ident, 3 keepalives, then seed
    assert 0x21 not in sids                                 # no warm-up read in this order
    assert any("1A 80 → 11 99 07 01" in m for m in _Run.said)
    assert any("7F 27 83" in m for m in _Run.said)


def test_engine_running_check_flags_a_set_candidate_bit():
    # T-35: 21 25 b0.4 set with the engine off → the BCU may read engineIsRunning.
    class _Run:
        def __init__(self): self.said = []
        def say(self, m=""): self.said.append(m)
        def timed(self, what, fn): return fn(), 0.0

    class _Sess:
        # 21 25 byte0 = 0x10 → bit4 set; the others clear.
        def read_block(self, lids):
            return {"24": b"\x00\x00", "25": b"\x10\x00", "26": b"\x00\x00\x00\x00"}

    run = _Run()
    bt.engine_running_check(run, _Sess())
    assert any("21 25 b0.4: SET" in m for m in run.said)
    assert any("21 24 b0.4: clear" in m for m in run.said)
    assert any("engineIsRunning" in m for m in run.said)


def test_engine_running_check_reports_all_clear():
    class _Run:
        def __init__(self): self.said = []
        def say(self, m=""): self.said.append(m)
        def timed(self, what, fn): return fn(), 0.0

    class _Sess:
        def read_block(self, lids):
            return {"24": b"\x00\x00", "25": b"\x00\x00", "26": b"\x00\x00\x00\x00"}

    run = _Run()
    bt.engine_running_check(run, _Sess())
    assert any("all engine-running candidates clear" in m for m in run.said)


def test_do_keypos_reads_inputs_bits_and_one_key_then_saves(tmp_path, monkeypatch):
    # keypos: one attempt in a position, with the inputs + engine-running bits, saved for diff.
    monkeypatch.setattr(bt, "LOG_DIR", str(tmp_path))
    said = []

    class _Sess:
        def open(self): pass
        def establish(self, attempts=2): return b"\xe5\x8f", None
        def read_block(self, lids):
            return {f"{l:02x}": b"\x00\x00\x00\x00" for l in lids}
        def unlock(self, swap=False, key_swap=None):
            return {"seed": b"\x85\x2e", "key": b"\x56\xd0", "ok": False, "nrc": 0x83,
                    "swap": swap, "key_swap": key_swap}
        def release(self): pass

    class _Run:
        stamp = "T"
        def say(self, m=""): said.append(m)
        def bcu(self): return _Sess()
        def timed(self, what, fn): return fn(), 0.0

    bt.do_keypos(_Run(), "key II", "engine off")
    import glob, json as _json
    files = glob.glob(str(tmp_path / "bcu_keypos_*.json"))
    assert len(files) == 1
    rec = _json.load(open(files[0]))
    assert rec["label"] == "key II"
    assert rec["unlock"]["reply"] == "7F 27 83"
    assert "20" in rec["lids"]
    assert any("27 01/02" in m or "7F 27 83" in m for m in said)
    assert any("engine-running" in m or "engineIsRunning" in m for m in said)


def test_do_keypos_warns_on_lockout(tmp_path, monkeypatch):
    monkeypatch.setattr(bt, "LOG_DIR", str(tmp_path))
    said = []

    class _Sess:
        def open(self): pass
        def establish(self, attempts=2): return b"\xe5\x8f", None
        def read_block(self, lids): return {f"{l:02x}": b"\x00\x00\x00\x00" for l in lids}
        def unlock(self, swap=False, key_swap=None):
            return {"seed": b"\x85\x2e", "key": b"\x56\xd0", "ok": False, "nrc": 0x37, "swap": swap}
        def release(self): pass

    class _Run:
        stamp = "T"
        def say(self, m=""): said.append(m)
        def bcu(self): return _Sess()
        def timed(self, what, fn): return fn(), 0.0

    bt.do_keypos(_Run(), "key off", "engine off")
    assert any("locked out" in m for m in said)

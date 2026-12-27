"""tools/td5_pull_log.py: fuel-cut detection on a held pedal (no hardware)."""
import tools.td5_pull_log as p


def _row(t, inj, pedal=90.0, mp=2.0, rpm=3000):
    return {"t": t, "injection_qty": inj, "accel_pedal_pct": pedal, "manifold_press": mp, "rpm": rpm}


def test_overboost_cut_is_found_with_the_boost_peak_before_it():
    rows = [_row(-0.25, 40), _row(0.0, 40, mp=2.05), _row(0.25, 40, mp=2.30),
            _row(0.5, 12, mp=2.20), _row(0.75, 38)]
    cuts = p.find_cuts(rows)
    assert len(cuts) == 1
    c = cuts[0]
    assert c["t"] == 0.5 and c["inj_from"] == 40 and c["inj_to"] == 12
    assert c["map_peak_1s"] == 2.30


def test_lifting_off_is_not_a_cut():
    # Overrun: the pedal moved, so the drop is the driver, not the ECU.
    assert p.find_cuts([_row(0.0, 40), _row(0.3, 40), _row(0.6, 5, pedal=8)]) == []


def test_lift_off_seen_one_read_before_the_drop_is_not_a_cut():
    # 2026-12-26 log, t≈431 s: pedal 81 → 8 → 0 %, injection fell only on the read after.
    rows = [_row(429.9, 43.7, pedal=80.2), _row(430.4, 43.5, pedal=81.5),
            _row(431.0, 25.8, pedal=8.4), _row(431.7, 0.0, pedal=0.0)]
    assert p.find_cuts(rows) == []


def test_part_throttle_and_stalling_are_not_cuts():
    assert p.find_cuts([_row(0, 22.6, pedal=22), _row(0.5, 22.6, pedal=22),
                        _row(1, 16.3, pedal=19)]) == []                    # part throttle
    assert p.find_cuts([_row(0, 23.5, rpm=760), _row(0.5, 23.5, rpm=760),
                        _row(1, 0.0, rpm=318)]) == []                      # engine stopping


def test_garbled_rpm_is_left_out_of_the_peak():
    lines = p.summarise([_row(0, 40, rpm=3900), _row(1, 40, rpm=63616)])
    assert any("peak rpm 3900.0" in s for s in lines)


def test_small_dips_and_idle_are_ignored():
    assert p.find_cuts([_row(0, 40), _row(0.3, 40), _row(0.6, 34)]) == []   # 15 % dip
    assert p.find_cuts([_row(0, 10), _row(0.3, 10), _row(0.6, 4)]) == []    # not under load


def test_missing_values_are_skipped_and_summary_handles_empty():
    assert p.find_cuts([_row(0.0, None), _row(0.3, None), _row(0.6, 10)]) == []
    assert p.summarise([]) == ["no data"]
    lines = p.summarise([_row(0.0, 40), _row(0.5, 40), _row(1.0, 10)])
    assert any("fuel cuts with the pedal held: 1" in s for s in lines)


def test_run_stops_when_the_link_dies_and_writes_no_stale_rows(monkeypatch, tmp_path):
    # 2026-12-27: cable pulled mid-run; the loop used to keep writing the last good values.
    import d2diag.kline, d2diag.kwp2000, d2diag.td5, d2diag.transport

    class _Td5:
        reads = 0
        def __init__(self, *a, **k): pass
        def open(self): pass
        def establish(self): pass
        def release(self): pass
        def read_faults(self):
            if _Td5.reads > 8:
                raise OSError("Device not configured")
            return []
        def read_lid(self, lid):
            _Td5.reads += 1
            if _Td5.reads > 8:                      # two good cycles of four LIDs, then dead
                raise OSError("Device not configured")
            return {"rpm": 800.0, "injection_qty": 5.0, "accel_pedal_pct": 0.0, "manifold_press": 1.0}

    for mod, name in ((d2diag.td5, "Td5"), (d2diag.kline, "KLine"),
                      (d2diag.kwp2000, "KWP2000"), (d2diag.transport, "SerialTransport")):
        monkeypatch.setattr(mod, name, _Td5 if name == "Td5" else (lambda *a, **k: None))
    out = tmp_path / "log.csv"
    assert p.run("dummy", 30, str(out)) == 0
    lines = out.read_text().splitlines()
    assert len(lines) == 1 + 2                       # header + the two good cycles only

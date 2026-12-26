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

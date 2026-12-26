"""tools/td5_pull_log.py: fuel-cut detection on a held pedal (no hardware)."""
import tools.td5_pull_log as p


def _row(t, inj, way1=4.2, mp=2.0, rpm=3000):
    return {"t": t, "injection_qty": inj, "accel_way1": way1, "manifold_press": mp, "rpm": rpm}


def test_overboost_cut_is_found_with_the_boost_peak_before_it():
    rows = [_row(0.0, 40, mp=2.05), _row(0.25, 40, mp=2.30), _row(0.5, 12, mp=2.20), _row(0.75, 38)]
    cuts = p.find_cuts(rows)
    assert len(cuts) == 1
    c = cuts[0]
    assert c["t"] == 0.5 and c["inj_from"] == 40 and c["inj_to"] == 12
    assert c["map_peak_1s"] == 2.30


def test_lifting_off_is_not_a_cut():
    # Overrun: the pedal moved, so the drop is the driver, not the ECU.
    assert p.find_cuts([_row(0.0, 40), _row(0.3, 5, way1=0.7)]) == []


def test_small_dips_and_idle_are_ignored():
    assert p.find_cuts([_row(0.0, 40), _row(0.3, 34)]) == []          # 15 % dip
    assert p.find_cuts([_row(0.0, 10), _row(0.3, 4)]) == []           # not under load


def test_missing_values_are_skipped_and_summary_handles_empty():
    assert p.find_cuts([_row(0.0, None), _row(0.3, 10)]) == []
    assert p.summarise([]) == ["no data"]
    lines = p.summarise([_row(0.0, 40), _row(1.0, 10)])
    assert any("fuel cuts with the pedal held: 1" in s for s in lines)

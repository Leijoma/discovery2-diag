#!/usr/bin/env python3
"""Td5 full-load pull logger: rpm, boost, fuel and MAF as fast as the K-line allows. Read only.

Built for one question: when the engine "pumps" above ~3000 rpm under load in a high gear,
is it the overboost fuel cut (boost overshoots, the ECU cuts injection, boost falls, fuel comes
back), or something else (fuel delivery, MAF)? The node logs at 1 Hz, which is too slow to see
that. This reads only the LIDs that matter, so it gets several reads per second.

Every cycle: `21 09` (rpm), `21 1C` (MAP, MAF, MAF volts), `21 1D` (injection, EGR, wastegate,
ECU air mass) and `21 1B` (accelerator tracks). Every 5th cycle `21 0D` (speed), every 20th
`21 1A` (coolant, intake air). The fault memory is read before and after, never cleared.

    PYTHONPATH=src python3 tools/td5_pull_log.py auto
    PYTHONPATH=src python3 tools/td5_pull_log.py /dev/cu.usbserial-XXXX [--seconds 300]

Connect with the engine running (or the ignition on), then drive. Stop with Ctrl-C, or it stops
after --seconds. Writes `logs/td5_pull_<time>.csv` and prints a summary of every fuel cut it found:
injection falling ≥25 % from one read to the next while the accelerator is held.

Someone else drives or holds the laptop: don't operate it while driving.
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

FAST_LIDS = (0x09, 0x1C, 0x1D, 0x1B)
SPEED_LID, SPEED_EVERY = 0x0D, 5
TEMP_LID, TEMP_EVERY = 0x1A, 20
COLUMNS = ["t", "rpm", "manifold_press", "maf_sensor", "maf_sensor_v", "injection_qty",
           "wastegate_modulator", "egr_modulator", "air_mass_model", "accel_way1",
           "accel_pedal_pct", "speed", "coolant_temp", "air_temp"]

CUT_DROP = 0.25      # injection falls by at least this fraction between two reads …
PEDAL_MIN_PCT = 50.0   # … with the pedal well down (a pull, not part-throttle modulation) …
PEDAL_HELD_PCT = 5.0   # … and moving less than this over the two reads before the cut and at it
LOAD_MIN_MG = 20.0     # and the read before was a real load, not idle or overrun
RPM_MIN = 1000.0       # an engine stalling or being switched off is not a cut
RPM_MAX = 6000.0       # single garbled rpm reads (63616 seen 2026-12-26) are dropped
DEAD_CYCLES = 5        # stop when every read in this many cycles in a row has failed

# On 2026-12-27 the USB cable was pulled mid-run: every read failed from then on, but the loop
# kept writing rows with the last good values (72 000 stale rows in 4 s of wall time). The loop
# now stops after DEAD_CYCLES all-failed cycles, and the fault read afterwards may fail too.

# Pedal and injection come from different LIDs, read ~0.5 s apart. On 2026-12-26 a lift-off
# showed up as the pedal going 81 % → 8 % one read *before* injection fell, so comparing only
# the two reads around the drop called it "pedal held". The pedal is now checked over three reads
# (i-2, i-1, i) and must stay ≥ PEDAL_MIN_PCT throughout; accel_pedal_pct is used instead of the
# raw track voltage because that is what the ECU acts on.


# ---- pure helpers (tested in tests/test_td5_pull_log.py) ----------------------------- #
def find_cuts(rows: "list[dict]") -> "list[dict]":
    """Fuel cuts under a held pedal: one event per read where injection_qty fell ≥CUT_DROP from
    the previous read, the previous read was ≥LOAD_MIN_MG, rpm is RPM_MIN..RPM_MAX, and the pedal
    stayed ≥PEDAL_MIN_PCT and within PEDAL_HELD_PCT over reads i-2..i.
    Each event carries the boost at the cut and the highest boost in the second before it, so an
    overboost cut (boost peaks, then fuel drops) stands out from a fuel-delivery problem."""
    out = []
    for i in range(2, len(rows)):
        a, b = rows[i - 1], rows[i]
        try:
            qa, qb = float(a["injection_qty"]), float(b["injection_qty"])
            rpm = float(b["rpm"])
            pedal = [float(r["accel_pedal_pct"]) for r in rows[i - 2:i + 1]]
        except (KeyError, TypeError, ValueError):
            continue
        held = min(pedal) >= PEDAL_MIN_PCT and max(pedal) - min(pedal) < PEDAL_HELD_PCT
        if (qa >= LOAD_MIN_MG and held and RPM_MIN <= rpm <= RPM_MAX
                and qb <= qa * (1 - CUT_DROP)):
            window = [r for r in rows[:i + 1]
                      if r.get("manifold_press") is not None and b["t"] - r["t"] <= 1.0]
            out.append({"t": b["t"], "rpm": b.get("rpm"), "inj_from": qa, "inj_to": qb,
                        "map_at_cut": b.get("manifold_press"),
                        "map_peak_1s": max((float(r["manifold_press"]) for r in window), default=None)})
    return out


def summarise(rows: "list[dict]") -> "list[str]":
    """Plain-text summary: peaks, read rate, and the fuel cuts."""
    if not rows:
        return ["no data"]
    def peak(k):
        vals = [float(r[k]) for r in rows if r.get(k) is not None]
        if k == "rpm":
            vals = [v for v in vals if v <= RPM_MAX]
        return max(vals) if vals else None
    dur = rows[-1]["t"] - rows[0]["t"]
    lines = [f"{len(rows)} cycles in {dur:.0f} s ({len(rows) / dur if dur else 0:.1f}/s)",
             f"peak rpm {peak('rpm')}, boost {peak('manifold_press')} bar abs, "
             f"injection {peak('injection_qty')} mg, MAF {peak('maf_sensor')} kg/h, "
             f"wastegate {peak('wastegate_modulator')} %"]
    cuts = find_cuts(rows)
    lines.append(f"fuel cuts with the pedal held: {len(cuts)}")
    for c in cuts:
        lines.append(f"  t={c['t']:6.1f} s  rpm {c['rpm']}  injection {c['inj_from']:.1f} → "
                     f"{c['inj_to']:.1f} mg  boost {c['map_at_cut']} bar (peak {c['map_peak_1s']} "
                     "in the second before)")
    return lines


# ---- the logger ---------------------------------------------------------------------- #
def run(port: str, seconds: float, out_path: str) -> int:
    from d2diag.kline import KLine
    from d2diag.kwp2000 import KWP2000
    from d2diag.td5 import Td5
    from d2diag.transport import SerialTransport

    td5 = Td5(KWP2000(KLine(SerialTransport(port, timeout=1.0)), tolerant=True))
    td5.open()
    rows: "list[dict]" = []
    try:
        print("TD5: establishing…")
        td5.establish()
        print("Faults before:", td5.read_faults() or ["(none)"])
        print(f"Logging to {out_path}. Ctrl-C to stop.")
        with open(out_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS + ["raw"], extrasaction="ignore")
            w.writeheader()
            t0 = time.monotonic()
            last = {}
            n = 0
            dead = 0
            try:
                while time.monotonic() - t0 < seconds:
                    lids = list(FAST_LIDS)
                    if n % SPEED_EVERY == 0:
                        lids.append(SPEED_LID)
                    if n % TEMP_EVERY == 0:
                        lids.append(TEMP_LID)
                    raw = []
                    failed = 0
                    for lid in lids:
                        try:
                            last.update(td5.read_lid(lid))
                        except Exception as exc:  # noqa: BLE001 — one bad read must not end the pull
                            raw.append(f"{lid:02X}:err {type(exc).__name__}")
                            failed += 1
                    if failed == len(lids):
                        dead += 1
                        if dead >= DEAD_CYCLES:
                            print(f"\nNo answer in {DEAD_CYCLES} cycles in a row "
                                  "(cable out or ignition off), stopping.")
                            break
                        continue  # don't write a row of stale values
                    dead = 0
                    row = {k: (round(last[k], 3) if k in last else None) for k in COLUMNS[1:]}
                    row["t"] = round(time.monotonic() - t0, 2)
                    row["raw"] = " ".join(raw)
                    rows.append(row)
                    w.writerow(row)
                    n += 1
                    if n % 4 == 0:
                        f.flush()
                        print(f"\r{row['t']:6.1f} s  rpm {row['rpm']}  boost {row['manifold_press']}  "
                              f"inj {row['injection_qty']}  MAF {row['maf_sensor']}   ",
                              end="", flush=True)
            except KeyboardInterrupt:
                pass
        try:
            print("\nFaults after:", td5.read_faults() or ["(none)"])
        except Exception as exc:  # noqa: BLE001 — the log is already saved; say why and move on
            print(f"\nFaults after: not read ({type(exc).__name__}: {exc})")
    finally:
        td5.release()  # 20/82 + close: never leave the link open
    print("\n".join(summarise(rows)))
    print(f"\nLog saved: {os.path.abspath(out_path)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("port", help="serial device, or 'auto' to detect the cable")
    ap.add_argument("--seconds", type=float, default=600, help="stop after this long (default 600)")
    args = ap.parse_args()
    from d2diag.ports import resolve_serial_port
    port = resolve_serial_port(args.port)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    os.makedirs(os.path.join(root, "logs"), exist_ok=True)  # logs/ is gitignored
    out = os.path.join(root, "logs", f"td5_pull_{_dt.datetime.now():%Y%m%d_%H%M%S}.csv")
    return run(port, args.seconds, out)


if __name__ == "__main__":
    raise SystemExit(main())

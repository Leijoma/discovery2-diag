#!/usr/bin/env python3
"""Generate the ESP32 decode table from the signal store — one source of truth.

The ESP firmware used to hand-copy `signals/td5.json` into a C `FIELDS[]` array. That
duplication is exactly what drifted during the MAF remap (the store said one thing, the
sketch another). This tool emits `esp32/kline_node/signals_td5.h` from the store, so the
ESP's offsets/scales/bias always track `signals/td5.json`.

The ESP logs a curated subset under short, Influx-friendly keys (e.g. `coolant_c` for the
store's `coolant_temp`); that mapping lives in `_FIELDS` below. Everything else — lid,
offset, kind, scale, bias — comes from the store.

    python3 tools/gen_signal_header.py            # write the header
    python3 tools/gen_signal_header.py --check     # fail if the header is stale (CI/tests)
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from d2diag.signals import load_signals  # noqa: E402

_HEADER_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "esp32", "kline_node", "signals_td5.h")

# ESP key  <-  store signal name. Order = the order fields appear in the C table.
# The ESP logs this curated subset; the sweep LIDs (1E/1F/20/36) are raw-only, not here.
_FIELDS = [
    ("rpm",           "rpm"),
    ("speed",         "speed"),
    ("battery",       "battery"),
    ("coolant_c",     "coolant_temp"),
    ("air_c",         "air_temp"),
    ("fuel_c",        "fuel_temp"),
                                       # ext_temp (1A@8) is left out: a constant 150.0 on the reference car
                                       # (rechecked 2026-12-29 against the cluster's 2 °C).
    ("throttle_v",    "accel_way1"),
    ("map_bar",       "manifold_press"),
    ("air_mass_model", "air_mass_model"),  # ECU air-mass value (1D@4), raw; not the sensor
    ("maf_sensor",    "maf_sensor"),   # PHYSICAL MAF sensor (1C@4), kg/h, belagt (T-01). New names
                                       # for both: Influx "maf" (= 1D@4) and "maf_raw" (= 1C@4) end 2026-12-25.
    ("inj_mg",        "injection_qty"),
    ("egr_pct",       "egr_modulator"),
    ("wastegate_pct", "wastegate_modulator"),
    ("rpm_error",     "rpm_error"),
    ("ambient_bar",   "ambient_press_1"),
    ("balance_1",     "balance_1"),
    ("balance_2",     "balance_2"),
    ("balance_3",     "balance_3"),
    ("balance_4",     "balance_4"),
    ("balance_5",     "balance_5"),
]

_KIND = {"u8": "U8", "u16": "U16", "s16": "S16", "u16le": "U16LE"}

# The node's SLABS view (web page, standstill only): what it decodes from SLABS reads. Same
# names as signals/slabs.json. Only LIDs the view reads: 21 54 heights, 21 50 ABS sensor
# voltages, 21 43 wheel speeds. Two rear height sensors only: the D2's levelling is rear axle.
_SLABS_HEADER_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "esp32", "kline_node", "signals_slabs.h")
_SLABS_FIELDS = [
    "height_left", "height_right",
    "abs_sensor_fr", "abs_sensor_fl", "abs_sensor_rr", "abs_sensor_rl",
    "wheel_speed_fr", "wheel_speed_fl", "wheel_speed_rr", "wheel_speed_rl",
]


def _fmt_float(v: float) -> str:
    """Compact but faithful C float literal (always has a '.' so it's not read as `1f`)."""
    s = f"{v:.9g}"
    if "." not in s and "e" not in s and "E" not in s:
        s += ".0"
    return s + "f"


def build_header() -> str:
    # Fuel-computer constants live with the Python _FuelComputer; emit them so the ESP's
    # on-node fuel calc can't drift from it (the header-match test guards this).
    from d2diag.web.sources import _INJ_PER_REV, _DIESEL_G_PER_L
    by_name = {s.name: s for s in load_signals("td5")}
    rows = []
    lids: "list[int]" = []
    for key, store_name in _FIELDS:
        sig = by_name.get(store_name)
        if sig is None:
            raise SystemExit(f"gen_signal_header: '{store_name}' not in signals/td5.json")
        if sig.offset_by_len:
            # The C table has one fixed offset per field; a length-dependent layout would be
            # decoded wrong on the other variant, so refuse rather than silently pick one.
            raise SystemExit(f"gen_signal_header: '{store_name}' has offset_by_len, unsupported")
        if sig.kind not in _KIND:
            raise SystemExit(f"gen_signal_header: kind '{sig.kind}' ({store_name}) unsupported")
        rows.append(
            f'  {{ "{key}", 0x{sig.lid:02X}, {sig.offset:2d}, {_KIND[sig.kind]:3s}, '
            f'{_fmt_float(sig.scale):>13s}, {_fmt_float(sig.bias):>10s} }},')
        if sig.lid not in lids:
            lids.append(sig.lid)
    lid_list = ", ".join(f"0x{l:02X}" for l in sorted(lids))
    body = "\n".join(rows)
    return (
        "// AUTO-GENERATED from src/d2diag/signals/td5.json by tools/gen_signal_header.py.\n"
        "// DO NOT EDIT. Regenerate: python3 tools/gen_signal_header.py\n"
        "// The ESP decode table is derived from the signal store so the two never drift.\n"
        "// Requires `enum Kind { U8, U16, S16 };` and `struct Field { … };` before include.\n"
        "\n"
        "static const Field FIELDS[] = {\n"
        f"{body}\n"
        "};\n"
        "static const size_t NFIELDS = sizeof FIELDS / sizeof FIELDS[0];\n"
        "\n"
        "// Unique LIDs to read each cycle (derived from FIELDS above).\n"
        f"static const uint8_t LIDS[] = {{ {lid_list} }};\n"
        "static const size_t  NLIDS  = sizeof LIDS / sizeof LIDS[0];\n"
        "\n"
        "// Fuel-computer constants — kept in sync with _FuelComputer (src/d2diag/web/sources.py).\n"
        f"#define INJ_PER_REV    {_fmt_float(_INJ_PER_REV)}   // injections per crank rev (5-cyl 4-stroke)\n"
        f"#define DIESEL_G_PER_L {_fmt_float(_DIESEL_G_PER_L)}   // diesel density\n"
    )


def build_slabs_header() -> str:
    by_name = {s.name: s for s in load_signals("slabs")}
    rows = []
    for name in _SLABS_FIELDS:
        sig = by_name.get(name)
        if sig is None:
            raise SystemExit(f"gen_signal_header: '{name}' not in signals/slabs.json")
        if sig.kind not in _KIND:
            raise SystemExit(f"gen_signal_header: kind '{sig.kind}' ({name}) unsupported")
        rows.append(
            f'  {{ "{name}", 0x{sig.lid:02X}, {sig.offset:2d}, {_KIND[sig.kind]:5s}, '
            f'{_fmt_float(sig.scale):>13s}, {_fmt_float(sig.bias):>10s} }},')
    return (
        "// AUTO-GENERATED from src/d2diag/signals/slabs.json by tools/gen_signal_header.py.\n"
        "// DO NOT EDIT. Regenerate: python3 tools/gen_signal_header.py\n"
        "// Decode table for the node's SLABS view (web page). Requires Kind/Field from kline_core.h.\n"
        "\n"
        "static const Field SLABS_FIELDS[] = {\n"
        + "\n".join(rows) + "\n"
        "};\n"
        "static const size_t NSLABS_FIELDS = sizeof SLABS_FIELDS / sizeof SLABS_FIELDS[0];\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="exit non-zero if the on-disk header differs from freshly generated")
    args = ap.parse_args()
    outputs = [(os.path.normpath(_HEADER_PATH), build_header(), len(_FIELDS)),
               (os.path.normpath(_SLABS_HEADER_PATH), build_slabs_header(), len(_SLABS_FIELDS))]
    if args.check:
        stale = False
        for path, generated, _n in outputs:
            current = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
            if current != generated:
                print(f"STALE: {path} differs from the signal store — run tools/gen_signal_header.py")
                stale = True
            else:
                print(f"ok: {path} matches the signal store")
        return 1 if stale else 0
    for path, generated, n in outputs:
        with open(path, "w", encoding="utf-8") as f:
            f.write(generated)
        print(f"wrote {path} ({n} fields)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

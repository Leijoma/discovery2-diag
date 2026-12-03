"""V8 (Bosch M5.2.1) fault-code dictionary: English and Swedish text per P-code.

`v8_dtc.json` is transcribed from Land Rover's own table ("PCM diagnostic trouble codes",
Technical Academy 02-13-LR-W, 1998): 165 codes with the MIL flag and drive cycle A–D, all
`belagt`. A community list (landroverforums.com thread 52504) adds per-code sub-fault
`variants`, 32 more codes (secondary air, CAN, EEPROM, gearbox P07xx) as `kandidat`, and the
thread's replies add `note_*` fields (e.g. P1171/P1174, where meanings in circulation differ).
The English text is the sources' wording; the Swedish is our translation. `references/v8_dtc.md`
is generated from the same file (`python -m d2diag.obd.dtc` prints it).

Note from the same document: only NAS (North American) cars light the MIL for a fault. Other
markets store the code and a "MIL event" but keep the lamp off (bulb check excepted).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_PATH = Path(__file__).with_name("v8_dtc.json")


@lru_cache(maxsize=1)
def v8_dtcs() -> "dict[str, dict]":
    return {r["code"]: r for r in json.loads(_PATH.read_text(encoding="utf-8"))}


def describe(code: str, lang: str = "en") -> "str | None":
    """Text for a V8 P-code in ``lang`` ("en"/"sv"), or None if the code isn't in LR's table."""
    r = v8_dtcs().get(code.upper())
    return None if r is None else r.get(lang) or r["en"]


def markdown() -> str:
    """The dictionary as markdown (for references/v8_dtc.md): the main table, then the forum
    list's detail variants and the notes, all in English and Swedish."""
    d = v8_dtcs()
    lines = ["| Code | Conf. | MIL | Cycle | English | Svenska |", "|---|---|---|---|---|---|"]
    for c, r in sorted(d.items()):
        mil = "?" if r["mil"] is None else ("Y" if r["mil"] else "N")
        tcm = " (gearbox)" if r.get("module") == "tcm" else ""
        lines.append(f"| {c} | {r['confidence']} | {mil} | {r.get('drive_cycle') or '–'} | "
                     f"{r['en']}{tcm} | {r['sv']}{' (växellåda)' if tcm else ''} |")
    lines += ["", "## Detail variants (forum list, kandidat)", "",
              "The ECU sets the same P-code for several sub-faults. The forum list names them:", "",
              "| Code | English | Svenska |", "|---|---|---|"]
    for c, r in sorted(d.items()):
        for v in r.get("variants") or []:
            lines.append(f"| {c} | {v['en']} | {v['sv']} |")
    lines += ["", "## Notes", ""]
    for c, r in sorted(d.items()):
        if r.get("note_en"):
            lines.append(f"- **{c}**: {r['note_en']}  \n  *Svenska:* {r['note_sv']}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(markdown(), end="")

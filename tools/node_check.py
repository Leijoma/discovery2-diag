#!/usr/bin/env python3
"""Quick health check of the K-line node from the Mac, in the car (read only by default).

  status     (default) /status + /data: network, WG, uplink, spill, Td5 session and data age,
             SLABS state, USB host, and whether the firmware has the aux inputs (`aux` in /data).
  roundtrip  Mute the node (`/log?on=0`, which sends 82), check it went quiet, resume, and time
             how long it takes to get a Td5 session back. This is what every Mac test does to the
             node, so it shows the cost and that the node comes back on its own.
  watch      Print one line per second (session, data age, rpm/speed if present) until Ctrl-C.

    python3 tools/node_check.py --node 10.9.0.9
    python3 tools/node_check.py roundtrip --node 192.168.4.23

The node is at 10.9.0.9 over WireGuard, or at its DHCP address on the Pi's AP (Discopi) when the
Mac is on that network. Stdlib only. Nothing here changes a setting, except the mute that
`roundtrip` always undoes.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request

DEFAULT_NODE = "10.9.0.9"


def get(host: str, path: str, timeout: float = 4.0) -> dict:
    with urllib.request.urlopen(f"http://{host}{path}", timeout=timeout) as r:
        return json.loads(r.read().decode())


def verdicts(status: dict, data: dict) -> "list[tuple[str, str, str]]":
    """(item, value, verdict) rows. Verdict is OK / WARN / INFO. Pure, so it is unit-tested."""
    rows = []

    def row(item, value, ok=None):
        rows.append((item, str(value), "INFO" if ok is None else ("OK" if ok else "WARN")))

    row("network", f"{data.get('net') or status.get('ssid')} ({status.get('rssi')} dBm)",
        (status.get("rssi") or -100) > -80)
    row("uptime", f"{status.get('uptime_s')} s")
    row("WireGuard", status.get("wg"), status.get("wg") == 1)
    row("last post (HTTP code)", status.get("last_post"), status.get("last_post") in (204, 200))
    row("spill pending / dropped", f"{status.get('spill')} / {status.get('spill_dropped')}",
        not status.get("spill_dropped"))
    row("spill untimed (lost)", status.get("spill_untimed"), not status.get("spill_untimed"))
    row("RTC (DS3231)", {0: "none", 1: "found", 2: "set the clock"}.get(status.get("rtc"),
                                                                      status.get("rtc")))
    row("logging (not muted)", data.get("logging"), data.get("logging") == 1)
    row("bridge (cable mode)", data.get("bridge"), data.get("bridge") == 0)
    row("demo", data.get("demo"), data.get("demo") == 0)
    row("USB host (Pi)", data.get("usb"))
    row("Td5 session", data.get("session"), data.get("session") == 1)
    age = data.get("age_ms")
    row("data age", f"{age} ms", age is not None and 0 < age < 5000)
    row("establish fails", status.get("estab_fails"))
    row("needs ignition cycle", data.get("ign_cycle"), data.get("ign_cycle") == 0)
    row("SLABS poll / hold", f"{data.get('slabs_poll')} / {data.get('slabs_hold')}")
    row("SLABS read this cycle", {0: "no", 1: "read", 2: "read+cleared"}.get(data.get("slabs_rd"),
                                                                         data.get("slabs_rd")))
    aux = data.get("aux")
    if aux is None:
        row("aux firmware", "absent (older firmware)")
    else:
        row("aux firmware", f"on={aux.get('on')} mask=0x{aux.get('mask', 0):X} ads={aux.get('ads')} "
                            f"rev={aux.get('rev')} swc_mv={aux.get('swc_mv')}")
    return rows


def do_status(host: str) -> int:
    status, data = get(host, "/status"), get(host, "/data")
    for item, value, v in verdicts(status, data):
        print(f"  {v:<4}  {item:<24} {value}")
    sig = data.get("signals") or {}
    if sig:
        print("  signals:", ", ".join(f"{k}={sig[k]}" for k in list(sig)[:8]))
    return 0


def do_roundtrip(host: str) -> int:
    print("muting…", get(host, "/log?on=0"))
    time.sleep(3)
    d = get(host, "/data")
    print(f"  after mute: logging={d.get('logging')} session={d.get('session')}"
          + ("  OK" if d.get("logging") == 0 and d.get("session") == 0 else "  WARN"))
    t0 = time.monotonic()
    print("resuming…", get(host, "/log?on=1"))
    while time.monotonic() - t0 < 90:
        time.sleep(1)
        try:
            d = get(host, "/data")
        except OSError:
            continue
        if d.get("session") == 1 and 0 < (d.get("age_ms") or 0) < 3000:
            print(f"RESULT: Td5 session back after {time.monotonic() - t0:.1f} s")
            return 0
    print("RESULT: no Td5 session within 90 s (check /status estab_fails, ignition)")
    return 1


def do_watch(host: str) -> int:
    try:
        while True:
            try:
                d = get(host, "/data", timeout=2)
                s = d.get("signals") or {}
                extra = " ".join(f"{k}={s[k]}" for k in ("rpm", "speed", "engine_rpm",
                                                         "vehicle_speed") if k in s)
                print(f"{time.strftime('%H:%M:%S')} session={d.get('session')} "
                      f"age={d.get('age_ms')}ms logging={d.get('logging')} {extra}")
            except OSError as exc:
                print(f"{time.strftime('%H:%M:%S')} unreachable: {exc}")
            time.sleep(1)
    except KeyboardInterrupt:
        return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="K-line node health check")
    ap.add_argument("mode", nargs="?", default="status", choices=["status", "roundtrip", "watch"])
    ap.add_argument("--node", default=DEFAULT_NODE, help=f"node host (default {DEFAULT_NODE})")
    a = ap.parse_args()
    try:
        return {"status": do_status, "roundtrip": do_roundtrip, "watch": do_watch}[a.mode](a.node)
    except OSError as exc:
        print(f"node {a.node} not reachable: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())

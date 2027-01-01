#!/usr/bin/env python3
"""BCU car tests for T-27 — connection conditions and warning-lamp snapshots (read only).

Three things in one tool, all from the Mac with the KKL cable on the OBD port:

  conn    BCU only, a few rounds: 5-baud init → read the input LIDs → keepalive → release.
          Times each step and counts how many LIDs answer. Answers "does the BCU talk in this
          state?" (ignition off, position I, II). Pass the state with --state.
  switch  Td5 → release → BCU → release → Td5, timed. Answers "can the node visit the BCU
          between Td5 reads, and what does a visit cost?".
  snap    One labelled snapshot of every input LID (read twice, to spot self-changing bytes),
          saved as JSON. Take one per lamp state ("ign on", "door open", "key pos 1"),
          then
  diff    compare two snapshots offline and list exactly which bits moved.
  unlock  T-32: try VittC's (D2Lens) seed→key, one attempt per session, high-byte-first order
          first and the swapped order in a second session only if the first was rejected with
          invalidKey. Stops at once on 7F 27 36/37 (attempt counter / time delay). On success it
          reads a few locked lamp LIDs (21 D8..DB, never 21 CC = EKA) to see whether they now
          carry their own data instead of echoing the previous reply.
  keypos  T-35: one clean unlock attempt in the CURRENT key position, after reading the inputs
          (21 20..2A) and the engine-running bits. Spends one key per run; set the position with
          --label ("key off"/"key I"/"key II") and run it once per position, then `diff` the two
          saved snapshots. Answers "does the 0x83 or the BCU's inputs differ by key position?".

`snap`/`diff` are the fallback for tools/map_gui.py: no browser needed, and the files stay
in logs/ for later. Only `21 xx` reads, `3E 01` keepalive and `82` StopCommunication are sent
(plus the Td5's normal session + seed/key in `switch`, and `27 01`/`27 02` in `unlock`). No
writes in any mode.

The node shares the K-line. With --node HOST the tool mutes it first (`/log?on=0`, which also
sends `82`) and resumes it at the end. Without --node, silence it from its web page yourself.

    PYTHONPATH=src python3 tools/bcu_car_test.py conn   auto --state "key on, engine off"
    PYTHONPATH=src python3 tools/bcu_car_test.py switch auto --state "key on, engine off"
    PYTHONPATH=src python3 tools/bcu_car_test.py snap   auto --label "handbrake on"
    PYTHONPATH=src python3 tools/bcu_car_test.py diff   logs/bcu_snap_A.json logs/bcu_snap_B.json
    PYTHONPATH=src python3 tools/bcu_car_test.py unlock auto --state "key on, engine off"
    PYTHONPATH=src python3 tools/bcu_car_test.py unlock auto --d2lens   # D2Lens's session order

⚠️ **Engine OFF, car stationary.** On 2026-11-29 a BCU session with the engine running blanked
the whole instrument pack except SRS for a couple of seconds and stopped a running indicator:
the BCU pauses its own work while we talk to it. Never run this with the engine running or
while driving. The tool asks before it touches the bus.
Logs: logs/bcu_car_<time>.txt (+ .raw.log with every byte).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime

_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(_ROOT, "src"))

# The live LIDs. 21 2B and up, including the sniff's D8..E9, echo the previous reply without
# SecurityAccess (car 2026-11-29), so reading them only adds echoes.
BCU_INPUT_LIDS = list(range(0x20, 0x2B))
LOG_DIR = os.path.join(_ROOT, "logs")

# T-32: what to read after an unlock. Each locked LID sits right after a live one, so an echo
# (the previous reply's data) is easy to spot. 21 CC (EKA) is deliberately absent: the code must
# never land in a log.
UNLOCK_PROBE = [0x20, 0xD8, 0x21, 0xD9, 0x22, 0xDA, 0x23, 0xDB]
NRC_STOP = {0x36: "exceededNumberOfAttempts", 0x37: "requiredTimeDelayNotExpired"}
NRC_INVALID_KEY = 0x35

# T-35: VittC (D2Lens) reads NRC 0x83 as UDS engineIsRunning, so the BCU may be refusing
# SecurityAccess because it thinks the engine is on. KWP2000 leaves 0x80+ to the manufacturer, so
# this is a lead, not a fact. These are our "engine running" input-bit candidates from 2026-11-29
# (set when the engine started; oil-pressure / D+ / engine-running candidates). Read them right
# before 27 01: if one is set with the engine OFF, the BCU really believes the engine is running —
# a car-side fault (e.g. oil-pressure switch or D+) that would explain the 0x83 on our car.
# (lid, byte, bit, label). Each byte is the data after the 61 <lid> header.
ENGINE_RUNNING_BITS = [
    (0x24, 0, 4, "21 24 b0.4"),
    (0x25, 0, 3, "21 25 b0.3"),
    (0x25, 0, 4, "21 25 b0.4"),
    (0x26, 3, 4, "21 26 b3.4"),
]


def engine_running_check(run: "Run", s) -> None:
    """Read the engine-running candidate bits before an unlock (T-35). Read-only."""
    lids = sorted({lid for lid, *_ in ENGINE_RUNNING_BITS})
    blk, _ = run.timed("read 21 24..26 (engine-running bits)",
                       lambda: s.read_block(lids))
    data = blk or {}
    set_bits = []
    for lid, byte, bit, label in ENGINE_RUNNING_BITS:
        raw = data.get(f"{lid:02x}")
        if raw is None or len(raw) <= byte:
            run.say(f"  {label}: LID not read")
            continue
        on = bool(raw[byte] & (1 << bit))
        run.say(f"  {label}: {'SET' if on else 'clear'}  (21 {lid:02X} = {raw.hex(' ')})")
        if on:
            set_bits.append(label)
    if set_bits:
        run.say("  >>> engine-running candidate SET with the engine off: "
                + ", ".join(set_bits)
                + " — the BCU may read this as engineIsRunning and reject 27 (T-35).")
    else:
        run.say("  >>> all engine-running candidates clear — 0x83 is probably not engineIsRunning.")


# ---- pure helpers (tested in tests/test_bcu_car_test.py) ----------------------------- #
def snapshot_record(label: str, state: str, pass1: "dict[str, bytes]",
                    pass2: "dict[str, bytes]") -> dict:
    """Two reads of the same LIDs → a JSON-able record. A LID whose bytes differ between the
    passes is marked unstable: it changes by itself, so a diff must not blame a stimulus.

    The reads are the data field only: `KWP2000._trim_to_header` already cuts the frame
    checksum off. (An earlier version dropped the last byte here as "the checksum"; with the
    trim in place, added 2026-12-05 in d292e0b, that threw away the fourth data byte of every
    BCU block. Found 2026-12-29 against the raw log. The 2026-11-29 snapshots predate the trim
    and are correct.)"""
    lids = {}
    for lid in sorted(set(pass1) | set(pass2)):
        a, b = pass1.get(lid), pass2.get(lid)
        lids[lid] = {"hex": (a or b).hex(" ") if (a or b) is not None else None,
                     "stable": a is not None and a == b}
    return {"label": label, "state": state, "time": datetime.now().isoformat(timespec="seconds"),
            "lids": lids}


def echo_lids(order: "list[str]", reads: "dict[str, bytes]") -> "list[str]":
    """LIDs whose reply equals the reply just before them in read order. A locked BCU LID
    answers positively with the previous reply's data (car 2026-11-29), so such a LID carries
    no data of its own. (A real LID can match its neighbour by chance; check those by hand.)"""
    out, prev = [], None
    for lid in order:
        cur = reads.get(lid)
        if cur is not None and prev is not None and cur == prev:
            out.append(lid)
        if cur is not None:
            prev = cur
    return out


def diff_snapshots(a: dict, b: dict) -> "list[str]":
    """Bits that differ between two snapshots, as `21 D8 b1.4 0→1` lines. LIDs that were
    unstable in either snapshot are reported separately, so they are not read as a lamp."""
    out = []
    none = {"hex": None, "stable": False}
    for lid in sorted(set(a["lids"]) | set(b["lids"])):
        ra, rb = a["lids"].get(lid, none), b["lids"].get(lid, none)
        if ra["hex"] is None or rb["hex"] is None:
            if (ra["hex"] is None) != (rb["hex"] is None):
                out.append(f"21 {lid.upper()}  answers in only one snapshot")
            continue
        ba, bb = bytes.fromhex(ra["hex"]), bytes.fromhex(rb["hex"])
        noisy = "" if ra["stable"] and rb["stable"] else "  (unstable: changes by itself)"
        if len(ba) != len(bb):
            out.append(f"21 {lid.upper()}  length {len(ba)} → {len(bb)}{noisy}")
            continue
        for i, (x, y) in enumerate(zip(ba, bb)):
            for bit in range(8):
                if (x ^ y) >> bit & 1:
                    out.append(f"21 {lid.upper()} b{i}.{bit}  {x >> bit & 1}→{y >> bit & 1}{noisy}")
    return out


def unlock_next(result: dict) -> str:
    """After one T-32 attempt: 'done' (unlocked), 'stop' (lockout NRC, wait), 'swap' (invalid key
    in the default order, try the other order once), or 'end' (anything else; no more tries)."""
    if result.get("ok"):
        return "done"
    nrc = result.get("nrc")
    if nrc in NRC_STOP:
        return "stop"
    if nrc == NRC_INVALID_KEY and not result.get("swap"):
        return "swap"
    return "end"


# ---- I/O ------------------------------------------------------------------------------ #
class Run:
    def __init__(self, port: str, mode: str, state: str) -> None:
        os.makedirs(LOG_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.stamp = stamp
        self.port = port
        self.raw = os.path.join(LOG_DIR, f"bcu_car_{stamp}.raw.log")
        self.log = open(os.path.join(LOG_DIR, f"bcu_car_{stamp}.txt"), "w", encoding="utf-8")
        self.say(f"bcu_car_test {mode}  port={port}  state={state!r}  {stamp}")

    def say(self, msg: str = "") -> None:
        print(msg)
        self.log.write(msg + "\n")
        self.log.flush()

    def _transport(self):
        from d2diag.transport import LoggingTransport, SerialTransport
        return LoggingTransport(SerialTransport(self.port, timeout=1.0), self.raw)

    def bcu(self):
        from d2diag.bcu import BCU_ADDRESS, Bcu
        from d2diag.kline import KLine
        from d2diag.kwp2000 import KWP2000
        return Bcu(KWP2000(KLine(self._transport(), target=BCU_ADDRESS), tolerant=True))

    def td5(self):
        from d2diag.kline import KLine
        from d2diag.kwp2000 import KWP2000
        from d2diag.td5 import Td5
        return Td5(KWP2000(KLine(self._transport()), tolerant=True))

    def timed(self, what: str, fn):
        t0 = time.monotonic()
        try:
            r = fn()
            dt = time.monotonic() - t0
            self.say(f"  {what:<28} OK    {dt:5.1f} s")
            return r, dt
        except Exception as exc:  # noqa: BLE001 — a failed step is a result, not a crash
            dt = time.monotonic() - t0
            self.say(f"  {what:<28} FAIL  {dt:5.1f} s  {type(exc).__name__}: {exc}")
            return None, None


def _node(host: "str | None", on: bool, run: Run) -> None:
    if not host:
        return
    url = f"http://{host}/log?on={1 if on else 0}"
    try:
        with urllib.request.urlopen(url, timeout=4) as r:
            run.say(f"node {'resumed' if on else 'muted'}: {r.read().decode().strip()}")
        if not on:
            time.sleep(2.0)  # let the node's 82 land and the bus go quiet
    except Exception as exc:  # noqa: BLE001
        run.say(f"node {url} not reachable ({exc}).")
        if not on:
            input("Silence the node from its web page (Silence bus), then press Enter… ")


def do_conn(run: Run, rounds: int) -> None:
    ok = 0
    for i in range(rounds):
        run.say(f"\nround {i + 1}/{rounds}")
        s = run.bcu()
        try:
            s.open()
            kw, _ = run.timed("BCU 5-baud init", lambda: s.establish(attempts=1))
            if kw is None:
                continue
            block, _ = run.timed(f"read {len(BCU_INPUT_LIDS)} input LIDs",
                                 lambda: s.read_block(BCU_INPUT_LIDS))
            run.timed("keepalive 3E 01", s.tester_present)
            n = len(block or {})
            run.say(f"  {n}/{len(BCU_INPUT_LIDS)} LIDs answered: "
                    + " ".join(k.upper() for k in sorted(block or {})))
            ok += n > 0
        finally:
            run.timed("release (82)", s.release)
        time.sleep(3.0)
    run.say(f"\nRESULT conn: {ok}/{rounds} rounds connected and read data")


def do_switch(run: Run, rounds: int) -> None:
    from d2diag.td5 import LIDS as TD5_LIDS
    for i in range(rounds):
        run.say(f"\nround {i + 1}/{rounds}")
        t = run.td5()
        t.open()
        r, _ = run.timed("Td5 establish", t.establish)
        if r is None:
            run.timed("Td5 release", t.release)
            continue
        run.timed("Td5 read", lambda: t.read_block(TD5_LIDS[:3]))
        gap0 = time.monotonic()
        run.timed("Td5 release (20 + 82)", t.release)
        # Car 2026-11-29: a BCU slow init straight after the Td5's 82 failed on the first
        # attempt every time (7.7 s = 2.9 + 2 + 2.9). Let the bus rest first.
        time.sleep(3.0)
        b = run.bcu()
        b.open()
        try:
            kw, _ = run.timed("BCU 5-baud init", lambda: b.establish(attempts=2))
            if kw is not None:
                # 21 20..28 hold the live data; 21 29 and up all return one identical
                # block (car 2026-11-29), so they are not worth a read.
                blk, _ = run.timed("BCU read 20..28", lambda: b.read_block(range(0x20, 0x29)))
                run.say(f"  {len(blk or {})} BCU LIDs answered")
        finally:
            run.timed("BCU release (82)", b.release)
        t = run.td5()
        t.open()
        r, _ = run.timed("Td5 re-establish", t.establish)
        gap = time.monotonic() - gap0
        run.say(f"  GAP Td5 → BCU → Td5: {gap:.1f} s ({'Td5 back' if r is not None else 'Td5 NOT back'})")
        run.timed("Td5 release", t.release)
        time.sleep(3.0)


def do_snap(run: Run, label: str, state: str) -> None:
    s = run.bcu()
    s.open()
    try:
        kw, _ = run.timed("BCU 5-baud init", s.establish)
        if kw is None:
            return
        p1, _ = run.timed("pass 1", lambda: s.read_block(BCU_INPUT_LIDS))
        p2, _ = run.timed("pass 2", lambda: s.read_block(BCU_INPUT_LIDS))
    finally:
        run.timed("release (82)", s.release)
    rec = snapshot_record(label, state, p1 or {}, p2 or {})
    safe = "".join(c if c.isalnum() else "_" for c in label)[:40]
    path = os.path.join(LOG_DIR, f"bcu_snap_{run.stamp}_{safe}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rec, fh, indent=1)
    order = [f"{lid:02x}" for lid in BCU_INPUT_LIDS]
    rec["echo"] = echo_lids(order, p1 or {})
    if rec["echo"]:
        run.say(f"echo of the previous reply (no own data): {' '.join(x.upper() for x in rec['echo'])}")
    unstable = [k.upper() for k, v in rec["lids"].items() if v["hex"] and not v["stable"]]
    run.say(f"\n{sum(1 for v in rec['lids'].values() if v['hex'])} LIDs answered; "
            f"unstable: {' '.join(unstable) or 'none'}")
    run.say(f"saved {path}")


D2LENS_KEEPALIVE_S = 6.0   # how long --d2lens holds the session on 3E 01 before unlocking
D2LENS_KEEPALIVE_EVERY = 2.0


def do_keypos(run: Run, label: str, state: str) -> None:
    """T-35: one clean unlock attempt in the current key position, with the input block and the
    engine-running bits captured first. Saves a snapshot (so two positions can be `diff`ed) that
    also carries this position's seed/key/NRC. ONE key is spent per run; the human sets the
    position between runs. Compares every key position's 0x83 and inputs, not the key algorithm."""
    s = run.bcu()
    s.open()
    rec = None
    try:
        kw, _ = run.timed("BCU 5-baud init", lambda: s.establish(attempts=2))
        if kw is None:
            return
        p1, _ = run.timed("inputs 21 20..2A pass 1", lambda: s.read_block(BCU_INPUT_LIDS))
        p2, _ = run.timed("inputs 21 20..2A pass 2", lambda: s.read_block(BCU_INPUT_LIDS))
        rec = snapshot_record(label, state, p1 or {}, p2 or {})
        engine_running_check(run, s)
        # One attempt, high byte first (D2Lens's default). unlock() makes a single try.
        r, _ = run.timed("SecurityAccess 27 01/02", lambda: s.unlock(swap=False))
        if r is not None:
            nrc = r["nrc"]
            reply = ("67 02 UNLOCKED" if r["ok"]
                     else f"7F 27 {nrc:02X}" if nrc is not None else "unexpected reply")
            run.say(f"  seed {r['seed'].hex(' ')}  key {r['key'].hex(' ')}  → {reply}")
            rec["unlock"] = {"seed": r["seed"].hex(" "), "key": r["key"].hex(" "),
                             "ok": r["ok"], "nrc": nrc, "reply": reply}
            if unlock_next(r) == "stop":
                run.say(f"  {NRC_STOP[nrc]}: BCU locked out. Wait at least 10 min (or cycle the "
                        "ignition) before the next position.")
    finally:
        run.timed("release (82)", s.release)
    if rec is None:
        return
    safe = "".join(c if c.isalnum() else "_" for c in label)[:40]
    path = os.path.join(LOG_DIR, f"bcu_keypos_{run.stamp}_{safe}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rec, fh, indent=1)
    run.say(f"\nsaved {path}")
    run.say("Compare two positions with:  python3 tools/bcu_car_test.py diff <fileA> <fileB>")


def do_unlock(run: Run, swap_first: bool, mixed: bool = False, d2lens: bool = False,
              sleep=time.sleep) -> None:
    swap = swap_first
    for attempt in (1, 2):
        order = ("mixed (seed high byte first, key low byte first)" if mixed else
                 "swapped (low byte first)" if swap else "normal (high byte first)")
        run.say(f"\nsession {attempt}: byte order {order}")
        s = run.bcu()
        s.open()
        step = "end"
        try:
            kw, _ = run.timed("BCU 5-baud init", lambda: s.establish(attempts=2))
            if kw is None:
                return
            if d2lens:
                # D2Lens's order (src/td5.cpp openBcuSession/pollBcu): identification 1A 80 right
                # after the init, then 3E 01 every 2 s, and SecurityAccess only on a later poll.
                ident, _ = run.timed("identification 1A 80",
                                     lambda: s._kwp.request(0x1A, b"\x80")[1:])
                if ident is not None:
                    run.say(f"  1A 80 → {bytes(ident).hex(' ')}")
                waited = 0.0
                while waited < D2LENS_KEEPALIVE_S:
                    sleep(D2LENS_KEEPALIVE_EVERY)
                    waited += D2LENS_KEEPALIVE_EVERY
                    run.timed(f"keepalive 3E 01 (+{waited:.0f} s)", s.tester_present)
            else:
                # Car 2026-12-29: a 27 01 sent straight after the init got no reply at all; after
                # one ordinary read and a short pause the BCU answered every seed request.
                run.timed("read 21 20 (warm-up)", lambda: s.read_local(0x20))
                sleep(0.3)
            # T-35: is the BCU seeing "engine running"? Skipped for --d2lens, which must
            # reproduce D2Lens's exact frame sequence with nothing extra before 27 01.
            if attempt == 1 and not d2lens:
                engine_running_check(run, s)
            r, _ = run.timed("SecurityAccess 27 01/02",
                             lambda: s.unlock(swap=False, key_swap=True) if mixed
                             else s.unlock(swap=swap))
            if r is None:
                return
            nrc = r["nrc"]
            run.say(f"  seed {r['seed'].hex(' ')}  key {r['key'].hex(' ')}  → "
                    + ("67 02 UNLOCKED" if r["ok"] else
                       f"7F 27 {nrc:02X}" if nrc is not None else "unexpected reply"))
            step = unlock_next(r)
            if step == "done":
                blk, _ = run.timed("read 20/D8..23/DB", lambda: s.read_block(UNLOCK_PROBE))
                order_hex = [f"{lid:02x}" for lid in UNLOCK_PROBE]
                data = blk or {}
                for lid in order_hex:
                    run.say(f"  21 {lid.upper()}  {data[lid].hex(' ') if lid in data else '-'}")
                echo = echo_lids(order_hex, data)
                run.say("  locked LIDs still echo: " + (" ".join(x.upper() for x in echo) or "none"))
        finally:
            run.timed("release (82)", s.release)
        if step == "stop":
            run.say(f"  {NRC_STOP[r['nrc']]}: stopping. Wait at least 10 min (or cycle the "
                    "ignition) before any new attempt.")
            break
        if step != "swap" or mixed:   # the mixed order is a single, deliberate attempt
            break
        swap = not swap
        sleep(12.0)  # let the bus and the BCU settle before the second order
    run.say("\nRESULT unlock: see the lines above; record it under T-32.")


def main() -> int:
    ap = argparse.ArgumentParser(description="BCU car tests for T-27 (read only)")
    ap.add_argument("mode", choices=["conn", "switch", "snap", "diff", "unlock", "keypos"])
    ap.add_argument("args", nargs="*", help="serial port ('auto'), or two snapshot files for diff")
    ap.add_argument("--state", default="", help="car state, e.g. 'key on, engine off' (logged)")
    ap.add_argument("--label", default="snap", help="snapshot label, e.g. 'handbrake off'")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--node", help="node host to mute first, e.g. 10.9.0.9 or its Discopi IP")
    ap.add_argument("--swap-first", action="store_true",
                    help="unlock: try the low-byte-first order first")
    ap.add_argument("--d2lens", action="store_true",
                    help="unlock: D2Lens's session order (1A 80, then 3E 01 for 6 s, then 27)")
    ap.add_argument("--mixed", action="store_true",
                    help="unlock: one attempt, seed high byte first and key low byte first")
    a = ap.parse_args()

    if a.mode == "diff":
        if len(a.args) != 2:
            ap.error("diff needs two snapshot files")
        sa, sb = (json.load(open(p, encoding="utf-8")) for p in a.args)
        print(f"A: {sa['label']} ({sa['time']})\nB: {sb['label']} ({sb['time']})")
        lines = diff_snapshots(sa, sb)
        print("\n".join(lines) if lines else "no bits differ")
        return 0

    from d2diag.ports import resolve_serial_port
    port = resolve_serial_port(a.args[0] if a.args else "auto")
    if input("Engine OFF and car stationary? Talking to the BCU can blank the cluster and stop "
             "the indicators for a few seconds. [y/N] ").strip().lower() != "y":
        return 1
    run = Run(port, a.mode, a.state)
    _node(a.node, False, run)
    try:
        if a.mode == "conn":
            do_conn(run, a.rounds)
        elif a.mode == "switch":
            do_switch(run, max(1, min(a.rounds, 3)))
        elif a.mode == "unlock":
            do_unlock(run, a.swap_first, a.mixed, a.d2lens)
        elif a.mode == "keypos":
            do_keypos(run, a.label, a.state)
        else:
            do_snap(run, a.label, a.state)
    except KeyboardInterrupt:
        run.say("\ninterrupted")
    finally:
        _node(a.node, True, run)
        run.log.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

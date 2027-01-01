# Test backlog — the living plan for what to do next in the car

**This is the single reference for "what do we test next".** Before a session in the
car (or with a borrowed diagnostic tool), open this file and pick items by context tag.
After the session, route each result to its permanent home (table below), then move the
item down to **Resolved** with the date and the outcome. Nothing else in the repo is a
to-do list for car work — `TODO.md` covers code and infrastructure only.

Updated 2026-11-12.

## How to use it

1. **Pick by context.** Every test carries the conditions it needs:
   `[drive]` moving, `[idle]` stationary with the engine running, `[key-on]` ignition on
   engine off, `[lift]` a wheel safely off the ground, `[tool]` a borrowed reference tool
   (Nanocom), `[offline]` no car needed.
2. **Run it.** Each item states the exact command, what to watch, and — importantly —
   the **decision rule**: what result means what. A test without a decision rule in
   advance is how we end up measuring the clock (see the method lessons in `TODO.md`).
3. **Route the result.** Then update this file: outcome + date, and move it to Resolved.

### Where results go

| Result | Home |
| --- | --- |
| LID → field mapping, scaling, confidence | `src/d2diag/signals/*.json` via `upsert_field` — never hand-edited |
| Protocol facts (framing, init, services, timing) | `references/<module>_*.md` + the summary in `references/protocol_state_handoff.md` |
| Verdicts on external repos/claims | `references/td5_externa_fynd.md` |
| Fault codes and the car's actual condition | the sister project `../Discovery 2/` — **not** here |
| Raw captures | `logs/` (gitignored; scrub VIN/EKA before anything is published) |

### Standing rules

- K-line is a shared bus: **one module at a time**, always ending with `release()` (`82`).
- SLABS must be polled lightly — see `references/slabs_protocol.md`.
- Airbag/SRS is **read-only**. No outputs, ever.
- macOS: `/dev/cu.*`, never `/dev/tty.*`.
- Anything that moves the car or actuates brakes: handbrake on, nobody underneath.

---

## Open tests

### P1 — Td5 air/boost mapping (the biggest open question)

#### T-31 `[drive]` — Does the replacement MAF run out of range at full load?
**Found 2026-12-26** (`tools/td5_pull_log.py`, log `logs/td5_pull_20261226_124746.csv`, three
full-throttle pulls in a high gear, warm engine). The Delphi AF10253-12B1 fitted 2026-12-25 tracks
load smoothly up to ~3600 rpm, but its signal (`21 1C`@6) reaches **4.95–5.0 V** there. At that
point the ECU drops `21 1C`@4 to **0 kg/h** and logs **"air flow circuit (Logged High)"**, which
was not in the fault memory before the drive. Example: 3623 rpm, 2.17 bar abs → 4.92 V,
669 kg/h; 3724 rpm, 2.21 bar → 4.96 V, 0 kg/h. Injection stayed ~41 mg/stroke on the substitute
value, so the engine pulled normally and the driver noticed nothing. A rough speed-density
estimate (2.5 l, VE ~0.9, 2.3 bar, ~40 °C charge) gives ~600 kg/h at 3500 rpm where the sensor
says ~650, and idle sat at the top of the reference range (63.7 of 55–65 kg/h), so the sensor
probably reads **5–10 % high** and hits the rail early. Not proven: we have no second sensor's
full-load voltage to compare with.
**Procedure.** Same pull with an OE-equivalent sensor (Siemens VDO 5WK9607Z / MHK100620), or the
old sensor if it is still alive, logged with `tools/td5_pull_log.py`; note `maf_sensor_v` and
`maf_sensor` at 3500 rpm full load and the fault memory after.
**Decision rule.** OE sensor stays clearly under 4.9 V at 3500–4000 rpm full load and logs no
"air flow circuit" → the Delphi part reads high; record the limit in the docs and treat
"Logged High" after full-load pulls as a sensor-quality sign, not a wiring fault. OE sensor also
reaches ~5 V → that is how the Td5 MAF behaves at full load, and "Logged High" there is normal.
Either way, record the ECU's cut-off voltage (≈4.95 V seen so far).

#### T-02 `[drive]` — Cross-check the two wastegate mappings
**Question.** We have `1D`@17 (u8 ×100/255 %, `kandidat`). BinOwl and SimonRafferty
independently claim `21 38` = wastegate modulator (u16/1000 %). Our idle capture has
`04 61 38 00 00` = 0.0 %, which is compatible but does not discriminate.

**Procedure.** Same drive as T-01. Add `21 38` (and `21 37`) to the read set and log a
boost pull: steady cruise → full-load pull to ~3500 rpm → overrun.

**Decision rule.** If `38`/1000 and `1D`@17 ×100/255 agree within a few percent across
the pull, **both** are confirmed and `38` becomes the preferred (natively scaled) source.
If they diverge, the one matching the published band (0 % idle, 20–40 % on boost, max
~40 %) wins; the other gets demoted. If `37` moves too, it is the EGR counterpart —
compare against `1D`@15.

#### T-03 `[drive]` — Name the `21 1D` fuelling fields
**Question.** BinOwl maps `1D`@0 = driver's fuel demand and `1D`@14 = idle fuel demand
(both u16 ×0.01, same scale as our proven `injection_qty` at @6). @14 was previously
"varies but unidentified".

**Procedure.** In the same log: idle (no pedal) → steady pedal → **overrun** (lift off in
gear) → idle again.

**Decision rule.** @0 should follow the pedal and drop to ~0 on overrun; @14 should be
roughly constant and only meaningful at idle (it is the governor's demand). If they
behave that way, write both to the store as `kandidat` with this test as the source.

#### T-04 `[idle]` — What is `21 1C`@6?
Constant `0x009C` (156) in every capture we have. Watch it across cold start, warm idle,
load. If it never moves it is a reserved byte — record that and stop looking.

#### T-05 — EGR Inlet %, still unlocated
`1D`@15 = EGR modulator is a solid candidate; `1D`@16 is a constant-0 dead byte, so the
Nanocom page order misleads here. `1D`@14 is now claimed as idle fuel demand (T-03), so
the remaining unknown bytes in `1D` need a differential drive. Low priority until T-01/02
are settled.

### P2 — Td5 read-only additions (cheap, no risk)

#### T-06 `[key-on]` — ECU identification `1A xx`
We never read `1A`. Ekaitza gives `1A 87` = VIN, `1A 9A` = ECU type, `1A 9B/9C` = further
IDs. Read all four once, note the framing and lengths.
⚠️ **The response contains the VIN** — the raw log must be scrubbed before it goes
anywhere public (`references/hex-PII` rule: hex-encoded VIN survives text scans).

#### T-07 `[key-on]` — Injector classification codes
Five-character codes per injector, in a Settings/identifier block the dashboard never
polls, so they are in **no** raw log we have. Needs a targeted read. Useful for the car
register (injector matching), not for live data.

#### T-08 `[key-on]` — TD5 switch bit fields `21 1E` / `21 36`
Still open. `1E` toggles `00 CA`↔`00 EA` (bit `0x20`); `36` sat constant `00 0D`.
Differential procedure: connect, then actuate **one at a time**, annotating the log:
brake pedal → clutch → cruise on/off → A/C request → transfer box high/low.
**Decision rule.** A bit that flips exactly with one actuation is that switch (`belagt`).
A bit that flips with two different actuations is not identified — repeat.

#### T-09 `[tool]` — `21 3D` feature/config block
14-byte status block, read in bulk with `21 3D 20 0E 32 24`. To decode it we need the
reference tool's **Settings → Feature/config** screen: all 21 ENABLED/DISABLED flags in
displayed order plus ECU Status. Read them off the screen; no sniff needed.

### P3 — SLABS

#### T-10 `[idle]` — Confirm session reliability across occasions
The init-pulse fix has only been tested over one afternoon. Run on cold start, after a
long standstill, and in the cold:
```
PYTHONPATH=src python3 tools/slabs_probe.py --quiet 5 --hold 30 --no-td5
```
**Decision rule.** ≥50 % hit rate per attempt and the dashboard connecting on the first
attempt = reliable, close the item. Anything worse: keep the raw logs, do not tune blind.

#### T-11 `[idle]` — Lower `retry_sleep`
SLABS `establish` waits 28 s between attempts, a legacy from the broken-timing era. Try
3–5 s and measure the hit rate over ~10 attempts. **Rule:** keep the shorter wait only if
the hit rate is statistically indistinguishable — and mix the order, do not run the two
settings as separate time blocks.

#### T-12 `[idle]` — Decide W5 and P4
Both implemented, disabled, unproven: `--init-idle 1000` and `--write-gaps 0,5`. The P4
measurement predates the exact wait, so it measured the wrong thing. Re-measure or delete
the flags — do not leave them as dead options.

#### T-13 `[idle]` — Scale the remaining SLABS analog LIDs
Open per `references/slabs_protocol.md`: `21 53/55` (supplies), `44/49/57`
(valves/voltages), `50` (ABS-sensor V). Read within the 1 Hz budget. For the settings
LIDs where LID→function is unsolved, the only method is differential: change **one**
setting, see which raw byte moves.

#### T-14 `[lift]` — Prove the wheel order
`wheel_speed_fl/fr/rl/rr` is a **hypothesis**. Jack up ONE wheel, spin it by hand, see which
field moves. Repeat for a second wheel → then the byte order is proven. Without jacking, it
stays a candidate — do not promote it on plausibility.

**Setup matters (corrected 2026-12-05).** The ABS sensors are passive and read speed, not
direction. If the opposite wheel on the same axle turns too (backwards, through the axle diff),
both fields show the same value and left/right can't be told apart. So:
- **Only one wheel off the ground**, the other three on the ground and **chocked both ways**.
  The opposite wheel is then held by the ground, and the diff carrier and propshaft turn
  instead.
- **Handbrake OFF.** The D2's handbrake is a transmission brake on the propshaft at the transfer
  box. Applied, it locks the axle diff carrier, so the lifted wheel either won't turn or
  drags the opposite wheel backwards. The earlier text here said "handbrake" — that was wrong.
- **Gearbox in neutral** (auto: N, not P), **centre diff lock off**, **engine off**, ignition
  in II (enough for SLABS). Axle stand under the lifted corner.
- Read `21 43` with `verify_ecu.py slabs` or the dashboard while turning the wheel steadily.

**Update 2026-11-25.** `21 50` (sensor voltage) is settled by a sensor-unplug test on a D2 V8
(GitHub issue #3): FR, RL, FL, RR, with RL by elimination. The store now assumes the same index
for `21 43`, so this test now only checks `21 43`.
- **Decision rule.** Only the spun wheel's field moves, and it is the one the store names →
  `21 43` is proven. Any other field moves → the two LIDs use different orders; fix `21 43`
  alone. **Two fields** move by the same amount → the opposite wheel turned too (check the
  handbrake and the chocks). That result is not valid; redo it.
- **RL check done (2026-11-26, issue #3).** RL alone unplugged → `21 50` = `72 00 72 72` and
  bit 5.5 current. `21 50`@1 = RL is measured now, not inferred. `21 43` still needs the jack test.
- **Axle-level result on a Defender (2026-12-19, issue #6, stoeppke).** One axle lifted at a time,
  both wheels turned by hand: front → `21 43`@0/@2, rear → @4/@6. That is "any other field
  moves", so per the rule above `21 43` was fixed alone: the store now has FR@0, FL@2, RR@4,
  RL@6, still kandidat, with left/right inside each pair assumed (the reference tool's screen
  labels and td5-launcher agree on FR, FL, RR, RL). `21 50` agreed with FR, RL, FL, RR at axle level.
  **What is left, on a D2:** (1) lift one axle, turn it, and check that the same pair moves as on
  the Defender. (2) The one-wheel setup above for left/right. Decision rule for (1), written
  2026-12-20: front → @0/@2 and rear → @4/@6 → the axle order holds on the D2. Any other pair →
  the D2 unit differs from the Defender's; record it and map the D2 on its own.

#### T-23 `[idle]` `[drive]` — SLABS hold: does a held session survive driving? (fault onset order)
**Why.** The owner's "four amigos" (ABS/TC/HDC + red brake lamp) light intermittently on most
drives and clear at the next ignition cycle. The logged block `21 11` has read `020` + `027` on
every one of 296 reads since 2026-08-31 (Influx `slabs.flog`) and `21 47` (current) has **never**
been non-zero. That is because we only reach SLABS after an ignition cycle at a standstill, when
the lamps have already cleared. The 2026-08-29 finding (Resolved) used **excursions**, which open
a *new* StartCommunication every time. It proves SLABS refuses new connections once the car has
moved. It does **not** test whether a session opened at a standstill and kept alive survives.
What we want is the **order** the SLABS faults appear in (does `020` trigger `027`, or the
reverse, or are they independent?).

**Procedure.** There are two ways to run it. Both use the same loop and cadence, one request/s:
`21 47` every 2 s, bare `3E` and `21 43` every 4 s, `21 11` about every 32 s. Neither logs engine
data during the run.
- **Mac (no flashing needed, preferred for the first run):**
  `PYTHONPATH=src python3 tools/slabs_hold.py auto` with the KKL cable. The ESP node must be
  muted or unplugged first. Or use `... /dev/cu.<esp> --esp` through the node's USB port, where
  the node yields the bus on its own. Prints edges live, writes `logs/slabs_hold-*.csv`, and
  **Enter** stamps a lamp mark (type e.g. `4 braking` first). The loop is
  `d2diag.slabs.hold`, unit-tested in `tests/test_slabs_hold.py`.
- **ESP node:** Settings → **SLABS hold: ON** (`/slabshold?on=1`). It logs to Influx. The setting
  is persisted, so every drive is a run until it is switched off. The firmware has **not been
  compiled yet** (no toolchain on the dev Mac 2026-11-12), so compile and OTA it before relying
  on it.
1. Ignition cycle, standstill, engine running. Wait for "SLABS held".
2. **Stand still for 2 min first.** If the session dies here, the cadence is the problem, not the
   speed. Stop and fix that before driving.
3. Drive normally. Note the time and the situation (braking, bump, creeping) when the amigos light,
   and whether it is 3 or 4 lamps.
4. Read back, either from the Mac CSV (`kind`=up/down/edge/status/mark, the same fields) or from
   Influx: `slabs_hold` (`alive`, `up_s`, raw `w43`) and `slabs_fault` (`block`=cur/log, `bit`,
   `state`, `seq` orders edges within one second, `base`=1 means the bit was already set at
   connect).

**Decision rule (set before the test).**
- **Session dies when the car starts to move** (`alive=0` with `up_s` matching the moment you
  pulled away): proven that SLABS also closes an open session in motion. Then the onset order is
  out of reach over K-line. Fall back to clear-and-drive (B-011 in `../Discovery 2/02-backlog.md`:
  `14 FF FF` at a standstill, drive, ignition cycle, read `21 11`). That gives which codes per
  drive, not their order.
- **Session survives and `21 47` gets bits when the lamps light:** current faults captured live.
  The `slabs_fault` `cur` edges, ordered by `seq`, give the onset order. Check it against the
  lamp count (3 = `020` alone, 4 = `027` involved). Bits other than `3.4`/`10.4` are new anchor
  points for `src/d2diag/slabs/faultmap.json`.
- **Session survives but `21 47` stays zero while the lamps are lit:** `21 47` is not where the
  lamp-driving faults live. Keep the raw capture and look at the other SLABS LIDs before
  concluding anything.
- **Bonus, any surviving run:** `w43` in motion gives the first moving wheel-speed data (scale +
  wheel order, T-14) and shows whether the FR wheel drops out at a `020` onset.

**Run log, Mac + KKL, 2026-11-12 (still open: no fault was provoked while driving).**
`logs/slabs_hold-20261112-*.csv`, five starts.
- **The held session lights the lamps.** The owner saw a "many lamps" combination come on when
  the session opened and go off a few seconds after pulling away. So it is our diagnostic session
  that lights them, not a fault: `21 47` read all-zero on every poll while they were lit. Don't
  take lamps seen during a hold run as fault onsets.
- **The session dies in motion.** 15:05:34: alive at 47.5 s with the wheels turning (`21 43`
  `eb 01 d1 01 ea 01 cc 01`, against `7c 00` ×4 at a standstill), then 3 empty `21` replies, down
  at 55.5 s. 15:08:51: last standstill read at 23.4 s, down at 34.5 s, consistent with pulling
  away. Lamps off and session dead come together, which fits SLABS ending the diagnostic session
  above a speed threshold. That is the first decision-rule branch, so far unconfirmed on a drive
  where the amigos actually lit. Two later starts (15:08:18, 15:08:41) got no connection at all
  (moved without an ignition cycle, as expected).
- **Next:** one more run where the amigos light *during* the drive. If the session is already
  dead by then, close T-23 on branch 1 and rely on read-and-clear per start.

#### T-24 `[drive]` — Which SLABS code latches per segment, and is Td5 bit 25.5 the amigos?
**Question.** The amigos stay lit until the ignition is cycled, so the driver sees only the
first onset per cycle. Two things are open:
- Which SLABS code latches in each segment (020 = 3 lamps, 027 = 4).
- Whether the unnamed Td5 fault bit `25.5` (byte 25 = road speed / cruise) has anything to do
  with the lamps.

On 2026-11-14, `25.5` came on at 15:36:30, the one onset with a known time. But it also came
on 9 times over two drives, nearly always below ~25 km/h after slowing, and again after the
ignition cycle at 15:41 without the lamps. It has toggled on almost every drive since
September.

`25.5` is not peculiar to this car. openhood (github.com/tuffjocke/openhood, issue #1,
2026-11-24) found it **set on a 1999 Defender** with an early MSB ECU. The Defender also had
`15.6` and `23.7` set, and no source names any of the three. So it is a normal state of the
road-speed input on at least one other Td5, not a fault peculiar to this SLABS. That weakens
"`25.5` is the amigos" but fits "`25.5` reacts to a weak or missing wheel-speed signal" equally
well. The Defender's ABS layout differs, so this doesn't change the decision rule. A
Nanocom/Testbook reading that names the bit would settle it.

**Setup.** Node firmware from 2026-11-15:
- SLABS read ~12 s after boot, before TD5.
- Read-and-clear stored even without an uplink (flash spill).
- `slabs_rd` in the heartbeat.
- **Amigos** button: `mark,src=node|pi` with `lamps`.

SLABS clear at start must be ON.

**Procedure.**
1. Normal driving. When the amigos light, press **Amigos** with the lamp count.
2. At the next stop, cycle the ignition and stand still until `slabs_rd` ≥ 1 (~15 s).
3. Repeat for at least 5 marked onsets.

**Decision rule (written 2026-11-15, before the data).**
- **Per segment.** Each `slabs_clear.flog_before` belongs to the segment that ended at that
  ignition cycle.
  - 020 alone + 3-lamp mark → the lamp count is the code, as B-011 assumes.
  - 027 in a segment marked 3 → that assumption is wrong.
  - A code set again in a segment with no mark → it recurred while the lamps were already lit.
- **Td5 25.5.**
  - It is linked to the lamps if ≥ 4 of 5 marks fall within 10 s after a `25.5` ON edge.
  - It is not linked if fewer than 2 of 5 do.
  - Anything in between is inconclusive.
  - Account for the base rate: `25.5` is ON a large share of low-speed time, so compare
    against random timestamps in the same drives.

**Progress 2026-11-17 (evening; local CET = UTC+1, driver's times ±1 min).** Two onsets of
4 lamps, no button marks (times from the driver's log).
- **Segment 19:39–~19:48** (onset 19:44, 4 lamps). Read-and-clear at the 19:39 key-on found
  the log empty. The read at the ~19:48 key-on (5 min idle) found **020 alone**. That
  record was spilled without a clock and reached Influx stamped on arrival at 20:03:16. So
  this was 4 lamps with 020 alone, against B-011's "020 alone = 3".
  - Td5 `25.5` went ON at 19:44:14 while slowing 40 → 23 km/h. That is 2 of 2 known
    onsets so far, but it also went ON at 20:05 and 20:06 with no lamps reported.
- **Segment ~19:48–20:03** (onset 19:57, 4 lamps). The read at the 20:03 key-on found the
  log **empty**, so no SLABS code latched for this onset. Either the lamps came from a
  non-latching condition, or from another module.
  - Td5 data for 19:46–20:03 never reached Influx: the node was on `Discopi` without a
    clock. **The relay's quarantine has it** (read-only read on 2026-11-22), but only in Pi-clock
    time, which runs from a restored, unsynced clock. Anchoring on the arrival stop (last row,
    speed 3) against the 20:03 key-on after the 4-min stop puts real time at about Pi-clock
    + 2 min (±1 min).
    - One node boot (poweron, `slabs_rd=2`) stood ~10 min, with SLABS reads every 60 s, all
      zero after the clear. It then drove ~3 min.
    - `25.5` went ON at Pi 18:54:38, about 19:56:40 local, shortly after moving off. That fits
      the 19:57 onset within the ±1 min anchor.
    - `5.0` + `17.2` went ON at about 19:58:40. `nfaults` moves with these bits.
- Cranking after the 4-min stop gave a `wdt` reset at 20:04:47, as on 2026-11-14.
  (Re-read after 2026-11-21: this could also have been the loose charger, see below.)

**Progress 2026-11-21 (first drive, local 18:55–19:21).** The driver saw 4 lamps twice. Each
time they stopped soon after and cycled the ignition. Influx has no exact times, and the Pi
marks are stuck in the relay's quarantine (no Pi clock).
- The engine was off at 19:00:45–19:02:26. The read at the 19:02:33 key-on found **020
  alone**. The log was last cleared empty at 17:51:45.
- The next key-on was probably the 19:03:53 boot. SLABS was silent there (old firmware). The
  read at 19:44:22 found **020 alone** again, latched during the rest of drive 1.
- So **3 of 3** four-lamp onsets with a SLABS code have 020 alone, and one (11-17 19:57) had
  none. Per the decision rule, the "020 = 3 lamps, 027 = 4" assumption is wrong; the lamp count
  does not identify the code.
- Td5 `25.5` went ON at 19:03:26 (~23 km/h, slowing), shortly before the second stop. Without
  marks this cannot be scored.
- **Caveat on ignition cycles.** On 2026-11-21 the node rebooted five times while driving (drive
  2, 20–75 km/h): the USB charger feeding it had a loose contact. Before that was fixed, a node
  boot is not proof of an ignition cycle. Here the 19:00:45 engine-off and the driver's account
  carry the segmentation.

**Data point 2026-11-29 (amigos, 4 lamps, ~12:09 local).** Td5 bit 25.5 went 0→1 at
11:08:30Z, as the car came to a stop (43 → 0 km/h). The driver saw the lamps within ~30 s.
25.5 then dropped at 11:10:14Z (38 km/h) and set again at 11:10:28Z (braking, 23 km/h), while the
lamps stay lit until the next ignition cycle. So 25.5 follows a *current* signal, not the
latched lamp, but its first onset lines up with the lamp onset. SLABS was unreachable all day
(T-25), so the latched code is unknown. Battery is new (14.0 V at idle). Logged in the sister
backlog (B-011 table).

**Not via the BCU (decided 2026-11-29).** The lamp states sit behind SecurityAccess in
`21 D8..E9`, and a BCU session blanks the cluster with the engine running (Resolved,
2026-11-29). Lamp onset keeps coming from the driver's Amigos mark. If an automatic onset is
wanted, the next option is an opto input on the ABS warning-lamp wire at the cluster
(`hardware/aux-inputs.md`, din2).

#### T-25 `[key-on]` — SLABS silent since 2026-11-12: the node or the module?
**Question.** SLABS has not answered a single StartCommunication since 2026-11-12 13:54Z.
That covers 3 drive days and every attempt, including 2026-11-17 at 10, 20 and 31 s after
key-on with the car standing still. The `sb` field shows only our own echo `81 29 F7 81 22`,
so TX and the bus are fine and TD5 answers as usual. Before 11-12, SLABS answered at most
standstill samples (69 on 2026-10-29).

The node's init code (`klineFastInit`, `slabsEstablish`) has not changed since 2026-08-29.
What changed since 11-12:
- Firmware: WiFi roaming with async scans, the Pi relay, the read-and-clear (it never ran),
  and the early SLABS sample.
- Car side: the T-23 held session on 11-12, and more amigos onsets.

SLABS has a narrower fast-init window than TD5 (`slabs_init_problem_brief.md`: TiniH must be
25 ± 1 ms). The node's TiniH is `delay(25)` + `Serial2.begin()` + write latency, and has never
been measured.

**Procedure.** Key-on, engine off, car never moved this cycle.
1. Node muted (Settings → Mute).
2. `PYTHONPATH=src python3 tools/verify_ecu.py slabs auto` with the KKL cable. Do 3 attempts.
3. If KKL fails too, cycle the ignition and try once more.

**Decision rule (written 2026-11-17, before the test).**
- KKL connects (C1 57 8F) → the module is fine and the node is the problem. Next: measure the
  node's TiniH on a scope or logic analyser, and make the pulse exact (busy-wait, keep the UART
  attached).
- KKL is silent as well → SLABS (car side) has stopped answering diagnostics. Route it to B-011
  in the car journal, with the amigos history.
- KKL connects only on a second ignition cycle → inconclusive; repeat on another day.

#### T-15 `[idle]` — ABS bleed commands, first live run
⚠️ **Brake system. Only during an actual brake bleed.** `abs_power_bleed(True/False)` and
`abs_module_bleed()` are proven from the sniff but have never been run from our code.
Verify each replies `71 22 20`. If only verifying without bleeding: pulse power_bleed
on→off, confirm the ack, and do **not** run the full module sequence.

### P4 — Other modules

#### T-26 `[key-on]` — V8 engine ECU (Bosch Motronic M5.2.1): which bus and protocol?
**Question.** The Discovery 2 V8 and the Range Rover P38 4.0/4.6 (1999–2002) use a Bosch
Motronic M5.2.1. No open source gives its address, init or services
(`docs/rover-v8/README.md`). Dealer-type tools (Nanocom/Blackbox, Lynx, Faultmate) read it,
and owners report mixed results with ELM327 generic OBD. Which of the standard ways does it
answer, and does anything open a Land Rover-specific channel? A tester with a V8 and an FTDI
KKL cable is available. SLABS, the airbag module and the BCU are the same modules as on our
Td5, so the existing `verify_ecu.py` covers those on his car.

**Procedure.** Ignition ON (position II), engine off, car stationary, nothing else on the OBD
port.
1. `PYTHONPATH=src python3 tools/verify_ecu.py airbag auto`. This proves that the cable and the
   bus work on that car.
2. `PYTHONPATH=src python3 tools/v8_probe.py auto` (~1.5 min, read only). Send back
   `logs/v8_probe_<time>.txt`.
3. If step 2 finds nothing at all, cycle the ignition, wait 30 s and run it once more.

**Decision rule (written 2026-11-25, before the test).**
- **5-baud 0x33 gives `08 08` / `94 94`** → generic OBD is ISO 9141-2. Positive `01 00` → a
  generic OBD source (PIDs + `03` codes) can be built straight away. Check the `48 6B <ecu>`
  source byte: that is the ECU's physical address, and the first one to try for an LR channel.
  A positive `06 00` matches Land Rover's document (Mode $06 is supported), and `07` lists any
  pending code that hasn't matured to a MIL yet.
- **5-baud 0x33 gives `xx 8F`, or the functional fast init `C1 33` answers** → generic OBD is
  ISO 14230. The same applies, and the physical address comes from the reply header.
- **A physical fast init answers C1** (0x10/0x11/0x12/0x01) → our KWP2000 stack carries over
  directly. Positive `21 01` → start a LID sweep like the Td5's. `7F 21 33` → reads need
  SecurityAccess, and we need a sniff of a dealer-type tool. `7F 21 12/11` → no `21` service
  there; try `18`/`1A` next.
- **Only DS2 answers (`12 xx A0 …`)** → it is BMW DS2, and openhood's `bmw-ds2` profile shows
  the frame format.
- **Airbag answers but the probe finds nothing** → Land Rover's own OBD document (§2.2, see
  `docs/rover-v8/README.md`) puts the M5.2.1 on K-line, so suspect our init, address or
  timing before the bus. Next: ask the tester to borrow a Nanocom/Lynx and passively sniff a session (a second
  cable as listener).
- **Airbag is silent too** → it is the cable or the connection, not the ECU. Repeat T-25's checks.

**First result (2026-12-03, tester's D2 V8, probe as committed in 9c7a19f: no `07`/`06 00` yet).**
- 5-baud 0x33 → `55 08 08`: **generic OBD is ISO 9141-2**.
- `01 00` is answered by **two** sources: `48 6B 12 …` and `48 6B 18 …`. 0x12 supports PIDs 01,
  03–09, 0C–11, 13–15, 18, 19 (fuel system, load, ECT, both banks' trims, rpm, speed, timing,
  IAT, MAF, TPS, four O2 sensors): the **engine ECU at 0x12**. 0x18 supports 01, 04, 0C, 0D, 11:
  the gearbox's OBD address. Per LR's M5.2.1 document the TCM's OBD data goes through the ECM,
  so 0x18 may be the ECM answering for the TCM (kandidat).
- `01 01`: 0x12 → `80 07 65 88`: **MIL on, 0 stored codes**; monitors supported: catalyst,
  evap, O2 sensor, O2 heater, all complete. 0x18 → `00 04 00 00`: MIL off, 0 codes.
- `03` → silent (both). Some ECUs don't answer mode 03 when they hold no codes. That fits
  "0 codes".
- The MIL bit is explained: the tester confirms the engine lamp is lit with the ignition on and
  the engine off. That is the normal bulb check, and the ECU reports it as "MIL on". Check: with
  the engine running, the lamp goes out and `01 01` byte A should read `00`.
- Fast init (0x33 functional, 0x10/0x11/0x12/0x01 physical) and DS2 at 0x12 → silent.
  Consistent with an ISO 9141-only ECU.
**Second run (2026-12-03 21:05, current probe, ignition on, engine off).**
- `07` silent like `03`. `02 02 00` → `42 02 00 00 00` from both 0x12 and 0x18: **no
  freeze-frame DTC**. So no stored or pending fault: the MIL bit is only the bulb check.
- `06 00` → `46 00 FF 88 00 00 00`: Mode $06 supported, as LR's document says. Reading the
  bitmap as TIDs 01–08, 09, 0D is kandidat.
- `01 05` → `69`: coolant **65 °C**. `01 0C` → `00 00` (engine off, from both sources).
- `01 10` → `02 2B` = **5.55 g/s MAF with the engine stopped**. A hot-film MAF should read ≈0
  with no airflow. Either the ECU reports a substitute value at standstill, or the sensor
  offset is high. Compare at idle (a healthy 4.0 V8 is roughly 4–7 g/s warm).
- **Tool bug: every fast init was invalid on this cable.** `low_ms` was 2.7–5.9 ms (ours ~40):
  his FTDI on macOS returns from the 360-baud pulse byte at once, so the line was never held
  low for 25 ms. Fixed in `SerialTransport.fast_init_low` (falls back to the break when the
  write returns in under 60 % of the pulse). The fast init and SLABS results from his car
  before this fix are inconclusive.
**Third run (2026-12-03 21:08, engine idling).** MIL bit now `00` (bulb check confirmed). Still no
codes, pending codes or freeze frame. Coolant `68` = 64 °C. rpm: 0x12 `0B 90` = **740**, 0x18
`0B 78` = 734 (two sources, same engine speed). MAF `02 93` = **6.59 g/s at 740 rpm**, plausible
for a part-warm 4.0 V8. The 5.55 g/s at standstill is then most likely a substitute or offset
value, not a fault (kandidat). Fast init still used the short pulse (fix not yet on his side).
**Fourth run (2026-12-03 21:13, with the pulse fix 5d7f456, engine off).** The fallback works:
`low_ms` 26.7–31.8 (the first, 337 ms, is the failed 360-baud try + W5 + break). **Every fast
init is still silent** with a valid pulse: functional 0x33, physical 0x10/0x11/0x12/0x01 (F1)
and 0x10 (F7). So the M5.2.1 doesn't answer KWP2000 fast init at these addresses. Its OBD side
is ISO 9141-2 only. MAF again `02 2B` = 5.55 g/s at standstill, identical to before: a fixed
substitute value, not a reading. Coolant `78` = 80 °C. A Land Rover channel, if there is one,
is more likely a 5-baud init to a physical address (e.g. 0x10/0x12/0x16) than fast init: next
probe step.
**Second car (GitHub issue #3, kiwi6068, 2000 D2 V8, probe run 2026-11-26, Linux FTDI).** An
independent M5.2.1 that agrees on every protocol point:
- 5-baud 0x33 → `55 08 08`, sources 0x12 and 0x18 again. The 0x12 `01 00` bitmap is
  `BF 9F F9 91`, not `BF 9F B9 80`: this ECU also supports PIDs 12 (secondary air), 1C (OBD
  standard) and 20 (next PID range). So the software differs between the two cars, and the
  PID set must be read from `01 00`, not assumed.
- `01 01` 0x12 → `01 07 6D 00`: MIL off, **1 stored code**; monitors include secondary air.
- **First real mode 03 reply:** `48 6B 12 43 15 90 00 00 00 00 AD` → **P1590** (ABS rough road
  signal), from 0x12 only. That proves `03` answers when a code is stored, so silence on the
  first car means "no codes" (belagt), and it proves the DTC decoding. The P1590 is most likely
  a side effect of his SLABS wheel-sensor unplug tests (SLABS supplies the rough road signal).
- Fast init with a valid pulse (26 ms low, 25 ms high, Linux break path): functional 0x33 and
  physical 0x10/0x11/0x12/0x01 (F1), 0x10 (F7) all silent. DS2 0x12 silent. An ELM327 also
  fails ATSP5 (`BUS INIT: ERROR`) and auto (ATSP0), but works with ATSP3/ATSP4.
- His own earlier test: **a 5-baud init straight to 0x18 answers alone with `08 08`**; 0x12
  gives no valid sync. So the physical 5-baud route is partly open. Next probe step: 5-baud
  to 0x18, then 0x10/0x12/0x16, and on 0x18 try `01 00` plus a KWP `21 01`/`1A 80` (read only).
**Second car, second run (issue #3, 2026-12-07, probe 83d78d2, ignition on, engine off).**
The owner reports Service Engine Soon and ABS/TC/HDC lamps lit.
- `01 01` 0x12 → `82 07 6D 00`: **MIL on, 2 stored codes**. `03` → `43 15 90 03 04 00 00` →
  **P1590 + P0304** (cylinder 4 misfire): the first multi-code reply, decoded correctly.
  P0304 explains his engine lamp.
- `02 02 00` 0x12 → `42 02 00 03 04`: **a freeze frame is stored, for P0304**. 0x18 → `00 00`.
  The probe now reads the freeze frame PIDs (`02 03/04/05/0C/0D 00`).
- `06 00` → `46 00 FF A8 80 00`. The first car gave `FF 88 00 00`, so the Mode $06 TID set
  also differs between the two cars' software.
- MAF `02 2B` = 5.55 g/s with the engine off: the **same value as the first car** at
  standstill. That settles it as a fixed substitute value, not a reading (belagt across two
  cars). Coolant `4D` = 37 °C, rpm `00 00` from both sources.
- Fast init (functional and all physical) and DS2: silent again with a valid pulse.
**Fast init is now settled across two cars:** the M5.2.1 does not answer it. `v8_probe.py` no
longer runs fast init or DS2 by default. It runs 5-baud 0x33 plus the new **5-baud physical
step** (0x18, 0x10, 0x12, 0x16): `--only slow5`. Decision rule for that step, written
2026-12-08 before the test:
- **0x18 answers `08 08` and `01 00` comes back from source 0x18 only** → 0x18 is a separate
  OBD node (the EAT's generic responder), not the engine's LR channel. Record it and look
  for the LR channel elsewhere.
- **Any address answers `xx 8F`** (KWP2000 key bytes) → that is a manufacturer channel. A
  positive `21 01`/`18 00 FF 00` there → start a LID sweep like the Td5's. `7F 21 33` → reads
  need SecurityAccess, and we need a sniff of a dealer-type tool.
- **`08 08` but a KWP read (`21 01`, `18`) is answered** → a manufacturer service on the
  ISO 9141 link. Same next step as above.
- **Nothing but 0x18 answers, and only with OBD** → 5-baud physical is closed too. The next
  step is a passive sniff of a Nanocom/Lynx/Faultmate session.

#### T-29 `[key-on]` — Defender Td5: does the engine side work as-is?
**Question.** The Defender Td5 (1998–2006) has the same Lucas/Delphi Td5 engine ECU as the
D2 Td5, so `Td5`, the seed→key in `td5/keygen.py` and the `21` LID mappings should carry over
unchanged (`references/portabilitet_andra_bilar.md`, target 1). Evidence so far is indirect:
openhood (github.com/tuffjocke/openhood, issue #1, 2026-11-24) read a 1999 Defender with an
early MSB ECU (EU2) with the same services, and its `21 1B` came back in the 10-byte form
(supply@8) that the signal store now handles by length. Our own tool has never run on a
Defender. The rest of the car is different: no air suspension, no Valeo BCU, no ACE, no EAT,
and on most cars no airbag. So only the engine is in scope. (Update 2026-12-19, issue #6: the
Defender's Wabco ABS answers at **0x29** with the same SLABS services, 12-byte fault blocks; see
`slabs_protocol.md`, "Third car". So `verify_ecu.py slabs` is meaningful on a Defender with ABS.)

**Procedure.** Ignition ON (position II), engine off, car stationary, nothing else on the
OBD port. Read only.
1. `PYTHONPATH=src python3 tools/verify_ecu.py td5 auto`. Send back the full output, the
   model year, EU2 or EU3 if known, and the ECU part number from its label (NNN…/MSB…).
2. If step 1 passes: `PYTHONPATH=src python3 tools/dashboard.py --serial auto`, start the
   engine, and compare rpm, coolant and boost against the cluster. A screenshot is enough.
3. Do not run `verify_ecu.py bcu`/`airbag`. Those modules aren't on the car, and a silent result
   says nothing. `verify_ecu.py slabs` is fine on a car with ABS (issue #6).

**Decision rule (written 2026-12-04, before the test).**
- **Fast init 0x13 answers, security unlocks and `21` reads decode plausibly** → the engine
  side works on the Defender. Note the ECU variant against the frame lengths (MSB/NNN, EU2/EU3)
  in `td5_externa_fynd.md`, and mark fields that read plausibly on that car in their `source`.
  A Defender profile is then only a different module list (README, dashboard).
- **Fast init answers but SecurityAccess fails (`7F 27 35`/`36`)** → the seed→key differs on that
  software. Record the seed/key bytes from the raw log and stop there.
- **Session and security are fine but a field is off** (wrong length, absurd value) → the LID
  layout differs on that variant. Record the raw frame, and handle it by frame length in the
  signal store as `21 1B` already is. Don't change the D2 mapping.
- **Fast init is silent** → check the cable, the port and the `low_ms` pulse in the raw log
  first (T-25, and the macOS FTDI short-pulse bug fixed in 5d7f456). Only then suspect the ECU.

#### T-30 `[key-on]` — Re-read the D2-JW mappings on the reference car (and settle `21 1B`@4)
**Why.** A second D2 Td5 proved `21 1E` (brake, cruise), `21 36` (fuel pump relay), `21 42`
(neutral, low range, reverse, centre diff lock) and `21 48` (analogue brake). See
`td5_externa_fynd.md`, "A second D2 Td5". They are `belagt` on that car, not on ours. The
same work says the short-form `21 1B`@4, our `accel_way3`, is the pedal **percent**, not a voltage.
**Procedure.** Ignition ON, engine off, stationary. Dashboard admin view, or `verify_ecu.py td5`
and `verify_ecu.py slabs` between steps. Press and release the brake, cruise master/SET/RESUME,
selector P→N→R, low range, centre diff lock: each 2× on, 2× off. Then the accelerator: rest, half,
**full** (3 reads each).
**Decision rule (written 2026-12-05, before the test).**
- A field flips with its control, and only it → add "re-read on the reference car" to its source.
  It flips the other way, or a neighbour flips → the cars differ; record both, change nothing
  until a third car settles it.
- `21 1B`@4 at full pedal reads ~10.0 as "V" (10000 raw) → it is the percent: promote
  `accel_pedal_pct`, retire `accel_way3` on the short form. It reads a track-like voltage
  (≤ ~5 V and mirrors way1/way2) → keep `accel_way3`, and `accel_pedal_pct` applies to the long
  form only.

#### T-33 `[key-on]` — BCU unlock in D2Lens's exact session order
T-32 rejected the D2Lens seed→key in all byte orders (Resolved, 2026-12-29). The one thing
D2Lens does differently from our tool is the order: identification `1A 80` right after the
init, then `3E 01` every 2 s, and SecurityAccess only on a later poll. Our tool did a `21 20`
read and unlocked 0.3 s later.
**Conditions.** As T-32: engine off, node off the bus, ignition off or II.
**Procedure.** `PYTHONPATH=src python3 tools/bcu_car_test.py unlock auto --d2lens --state
"ignition off, engine off"`: one key, high byte first (D2Lens's default), after `1A 80` and
6 s of keepalives. It logs the `1A 80` reply for comparison with VittC's BCU.
**Decision rule.** `67 02` → the order matters, not the algorithm; record it and repeat once to
confirm. `7F 27 83` again → the algorithm doesn't fit our BCU, and we stop until VittC answers
(his BCU's `1A 80` and wrong-key NRC). `36/37` → stop and wait as in T-32.

#### T-17 `[idle]` — Autobox (EAT) read faults
The one module we have never got fault codes out of. Engine **running**, selector in
**P/N**. Framing is solved (`72 <len> <data> <XOR-cs>`) and `72 05 04 00 73` →
`72 09 60 01 00 00 00 00 1B` is confirmed — but the response's meaning is unknown, so do
not interpret it as a fault count yet. Note verbatim what comes back.

#### T-18 — Airbag live verification
Implemented, addressed framing at `0x5B`, read-only by construction, **never verified
against the car**. A single successful establish + read-faults is all that is needed.
⚠️ Read only. No outputs.

**First attempt (2026-12-25, reference car, Mac + KKL, SRS lamp lit).** No answer at all on
`0x5B`: 30 slow-init attempts, not even a `55` sync. Tried with the engine running (3 + 6
attempts, 2 s and 20 s apart), with the ignition in II and the engine off (6 attempts, 20 s
apart), and straight through an ignition off → on (12 attempts, 3 s apart). In the same session
the BCU answered a 5-baud init to `0x40` at once (`E5 8F`), so the cable and our slow-init path
worked. Inconclusive for our code: the module itself was silent. The reference tool reached it
on 2026-08-09 (`logs/faultread-20260809.log`; it too needed 4–5 inits ~20 s apart), when it held
004 + 022 "open circuit intermittent", cleared 2026-08-10. The lamp is lit again now.
**Decision rule for the next try (written 2026-12-25):** first check the SRS fuse and, battery
disconnected, the module connector.
- **Fuse or connector at fault, fixed, and `0x5B` answers** → run the read. That verifies T-18,
  and the faults tell what lit the lamp.
- **Power fine but `0x5B` still silent** → the module or its K-line wire. Next is a reference
  tool on the car: if it can't reach the module either, it's the car; if it can, sniff it and
  compare its init timing with ours.

#### T-28 `[key-on]` — Webasto FBH (Thermo Top Z): does it answer W-Bus on OBD pin 13?
**Question.** The FBH's diagnostic wire goes to OBD **pin 13**, not the shared K-line, and it
speaks Webasto W-Bus (2400 8E1), not KWP2000 (`references/webasto_fbh.md`). Does it answer, and
what are its identity, operating hours and stored faults? It has never been read: the reference
tool can't.

**Procedure.** Read only.
1. Multimeter: continuity OBD pin 13 ↔ C0925 pin 2 (heater connector), red 0.5 mm² wire.
2. OBD breakout: KKL cable pin 7 → car pin 13 **only**, car pin 7 open; ground 4/5 and +12 V 16
   straight through. Never bridge 7 and 13.
3. Ignition off or on, engine off. `PYTHONPATH=src python3 tools/wbus_probe.py auto`. Send back
   `logs/wbus_probe_<time>.txt`.
   **Or through the node** (the user's route, 2026-12-02): move the node's L9637D K pin from
   OBD 7 to OBD 13 on its board, then `/fbh?mode=1` (persisted; stops all Td5/SLABS traffic)
   and `/fbh?read=1`. The reply is the same read as the probe, as text; every read also goes to
   Influx as `fbh` (raw replies in `raw`). `/fbh?mode=0` before moving the wire back to pin 7.

**Decision rule (written 2026-12-02, before the test).**
- `51 0A`/`51 0B` answer (ack, checksum OK) → W-Bus confirmed on pin 13. Record version, name,
  capabilities (`51 0C`), hours/starts (`50 06`) and the error list; route faults to the sister
  repo. Field meanings from the 2011 notes stay kandidat until a value is checked (e.g. `50 05`
  supply voltage against a meter).
- Only our echo comes back → no heater on that pin with this wake-up. Check step 1; then try
  with the ignition on and the engine running below 5 °C (alternator feed live), in case the
  control unit sleeps without it.
- Bytes come back but every checksum fails → wrong serial format: check 8E1 and try 9600 baud
  (newer W-Bus) before concluding anything.
- No continuity in step 1 → the wire is cut or not fitted; diagnose at C0925 directly.

**Result so far (2026-12-02, through the node, outside temperature ~11 °C).** 0/14 answered
in all three states: ignition off, ignition on, engine running. Every request heard its own
5-byte echo cleanly (`/fbh` now prints `heard N B, echo 0/1`), so the node's TX and RX work on
pin 13 at 2400 8E1. Nothing at all followed the echo: no reply, no NAK, no garbage. That rules
out a wrong serial format (that would give bytes with bad checksums). Still open: is the wire
fitted (step 1, not done yet), and does this unit speak W-Bus at all? The heater only *burns*
below ~5 °C, but its control unit should answer diagnostics regardless, so the 11 °C isn't
expected to explain the silence. Next: step 1 with a meter, plus the voltage on pin 13 to
ground (node unplugged, ignition on).

**Hypothesis (2026-12-03, unverified).** Some owner documents say the FBH diagnostic wire is
not run to the OBD socket at all on production cars, despite the circuit diagram. That fits a
clean echo with total silence. Check first: is there a terminal in OBD cavity 13? An empty
cavity settles it (wire not fitted → record in `references/webasto_fbh.md`). If so, reach the
heater at C0925 pin 2 (often a taped-back lead near the heater) with the node's K pin or a
second L9637D, or with the KKL cable and `tools/wbus_probe.py`. Firmware and tools are
unchanged either way.

**Socket checked (2026-12-03, photo of the back of the car's OBD socket).** Five wires are
fitted: purple and red in the bottom row, pink and black (×2) in the top row. Seen from the back
the numbering is mirrored. Read that way, purple sits at 16 (LR purple = battery feed), red
three cavities in at **13** (the FBH's red 0.5 mm² wire), pink at 7 (K-line) and black at 4/5.
So on this car a wire *is* fitted at pin 13 (reading the cavity from a photo: confirm with the
meter). That doesn't prove it reaches the heater, and the node's echo doesn't prove contact
either: the L9637D echoes its own TX even with K floating. Next: the voltage on pin 13 to ground
with the node out and the ignition on (an idle W-Bus line should sit near battery voltage,
pulled up by the heater), then continuity to C0925 pin 2.

**Measured (2026-12-03).** 12 V between pin 5 and pin 13 (ignition on) in the car's socket with
the node unplugged: the wire is live. The 0/14 silence was then either the node not actually
reaching pin 13 (check continuity: node plug pin 13 ↔ the L9637D K pin on its board) or a
protocol mismatch (wake-up, address, or an older pre-W-Bus diagnostic on this unit).

**Partly answered (2026-12-03).** Not W-Bus: the heater speaks **KWP2000 at address 0x51** on
pin 13 (fast init; StartCommunication answers with keybytes C2 46). Every read service is
refused with NRC 12. Details in `references/webasto_fbh.md`. Still open: which request format
or service set it accepts. Next: try `3E 01`, `27 01` (seed request only), and other
`10` session types; better still, sniff a Testbook/T4 or Webasto Thermo Test session on pin 13.
**Lead (2026-12-03, web).** Webasto's Thermo Test manual lists the D2 heater as "TT-Z BMW"
over K-line, and BMW's SGBD for that heater generation (ZUHEIZ) is **DS2**. Next car test,
read only: DS2 9600 8E1 IDENT to 0x6B (`6B 04 00 6F`). If that is silent, sweep the IDENT over
all addresses. Decision rule: any XOR-valid DS2 reply → DS2 confirmed, then try FS_LESEN (`04`).
All silent → back to the KWP 0x51 wall (sniff a real tool). Details in `references/webasto_fbh.md`.
**Result (2026-12-03):** DS2 silent on all 256 addresses. KWP 0x51: `10 xx` for all xx and `3E`
from all tester addresses → NRC 12. Remaining route: sniff Webasto Thermo Test ("TT-Z BMW",
Windows + KKL cable) on pin 13.

### P5 — Needs a borrowed reference tool `[tool]`

#### T-19 — Screen values to correlate against raw bytes
We already have the raw bytes for most blocks; what we lack is the tool's plain-text
values. Highest value, no sniffing required — write down **all** values in **displayed
order**:
- SLABS → ABS Inputs (wheel speeds, ABS sensor V, valves, pump monitor/relay, battery,
  ECU supply, ground ref, HDC brake, engine speed/torque/throttle) → vs `21 43/44/49/50/57`
- SLABS → SLS Inputs (L/R height, sensor supply, L/R volts, exhaust valve, compressor
  relay) → vs `21 53/54/55`
- TD5 → Settings → Feature/config → solves T-09
- TD5 → the MAF/air-flow live value (T-01 is resolved, 2026-12-25; a reference reading would only confirm the scale)

#### T-34 — Borrowed Nanocom: clean BCU seed→key pairs, settings and lamps (checklist)
**Why.** T-32/T-33 can't tell whether the D2Lens model is wrong for our BCU or our session is.
A few **clean, accepted** seed→key pairs from the reference tool settle it offline in seconds,
and give VittC (or us) something to fit against if the model is wrong. The 2026-08 BCU pairs were
useless because the **KKL cable** used as a passive tap loaded the bus and flipped bits. The
**ESP32 transistor tap** (`esp32/kline_sniff`, RX-only) gave clean frames on 2026-08-08 (a
complete Td5 seed→key→`67 02`), so this time sniff with that tap only.

**Rig (before the car).**
- [ ] ESP32 tap flashed with `esp32/kline_sniff/kline_sniff.ino`: OBD pin 7 → 220 kΩ → BC337
  base, collector → GPIO16 with 10 kΩ to 3.3 V, emitter and OBD pin 4/5 → ESP32 GND. It never
  transmits.
- [ ] Y-cable on the OBD socket: tap on one branch, Nanocom on the other. **Node unplugged**
  (it would talk on the bus), and the KKL cable unplugged.
- [ ] Mac: `python3 tools/esp32_read.py /dev/cu.usbserial-XXXX logs/nanocom-<date>.log`.
  Type a **marker + Enter** before every click (`>>>` rows). `q` + Enter to quit.
- [ ] First check: the Nanocom reaches the Td5 with the tap in place, and the log shows clean
  frames (checksums verify, e.g. `tools/analyze_capture.py`).

**Car.** Engine **off**, car stationary. BCU steps with the ignition in II unless noted.

1. [ ] **BCU unlock pairs (the main goal).** Marker `bcu connect N` → Nanocom: Valeo BCU →
   connect → read one harmless page (faults or inputs) → back out / disconnect. Repeat **5–10
   times** (`N` = 1, 2, …). Each connect is one SecurityAccess = one seed→key pair. Wait ~20 s
   between connects; if the BCU stops answering after an ignition cycle, wait a minute.
2. [ ] **One run with the ignition off** (marker `bcu connect ign off`), to see whether the
   tool's unlock behaves differently there.
3. [ ] **Settings page, read only.** Marker `bcu settings` → open it, then photograph or note
   every setting in displayed order (market, gearbox, HDC, cruise, alarm, DRL, belt chime, …).
   ⛔ Don't change anything. This maps `21 C6/CA/CB/CE/D4..D7/EA/EB` byte by byte.
4. [ ] **Instruments / warning-lamp page.** Marker `bcu lamps` → open it. If possible switch
   something visible (handbrake on/off, a door open/closed) with a marker per change. Maps the
   lamp states in `21 D8..E9` (T-27).
5. [ ] **Airbag (T-18).** Marker `srs connect` → does the Nanocom reach the airbag ECU now?
   Read faults only. If it can't connect either, it's the car (fuse/connector), not our init.
6. [ ] **If time: T-19 screen values** (SLABS and Td5 pages listed there).

⛔ **Never:** the EKA page (the code would be in the log, and we already have it), key or
transponder programming, settings writes, alarm/immobiliser functions, BCU actuators.
`logs/` is never committed.

**Decision rule (written before the capture).** For every clean pair, compute the D2Lens key in
all four byte orders:
- One order reproduces **every** accepted key → the algorithm is right; our rejection is in our
  session (order/timing). Copy the tool's exact sequence and timing into `bcu_car_test.py` and
  retry once.
- No order reproduces them → the model doesn't fit our BCU. Send VittC the pairs and our `1A 80`.
  With 10+ pairs, try fitting the model's constants ourselves (offline).
- Pairs still corrupt (checksums fail) → the tap loads the bus; fix the rig before anything else.
Settings and lamp findings go into `references/valeo_bcu_capabilities.md` and the signal store
as `kandidat`; airbag faults go to the sister project.

#### T-20 — Fault read across all modules
Per-module checklist with the exact wording to note down:
`references/fault_read_checklist.md`. Codes go to the sister project.

### P6 — Offline `[offline]`

#### T-21 — Decode `21 0E` / `21 32` (homologation / map variant)
We already hold the bytes: `61 0e 73 73 75 75 74 74 64 64 70 70 30 30 30 30 38 38` —
ASCII with every character doubled ("ssuuttddpp00008 8"). Work out the field split and
what the variant string means; no car needed.

#### T-22 — Distinguish comms glitches from real sensor faults
Signals sharing a LID are read in one request, so a bad read corrupts them together.
Whole-LID corrupt = comms glitch (~1 % baseline); one signal bad while its LID-mates are
valid = a real sensor/circuit fault, corroborated by the ECU's own DTC. Tag CSV/snapshot
rows with a `comms_glitch` marker and classify in the analysis. Detail in `TODO.md`.

---

## Resolved

Move items here with the date and what actually settled them — including the ones that
came back inconclusive, so we do not re-run them blind.

- **2026-12-30 — T-35: `0x83` is not engineIsRunning on our BCU.** VittC (D2Lens) read the
  NRC `0x83` as UDS `engineIsRunning`. Tested with `tools/bcu_car_test.py keypos` (new mode:
  reads `21 20..2A` + the engine-running candidate bits, then one key), engine off, node off the
  bus, one attempt per key position:

  | Key position | BCU init | Engine-running bits (engine off) | Unlock |
  |---|---|---|---|
  | off (0) | no response (asleep) | — | — |
  | I (accessory) | connects | all clear | `7F 27 83`, seed `ce 39` |
  | II (ignition) | connects | all clear | `7F 27 83`, seed `f7 d8` |

  Key position does not change the rejection: both I and II give the same `0x83` on fresh seeds.
  All four engine-running candidates were clear with the engine off, and a read-only `snap` with
  the engine idling confirmed they genuinely **set** when it runs (`21 24` b0.4, `21 25` b0.3/b0.4,
  `21 26` b3.4 — now promoted to proven in `valeo_bcu_capabilities.md`). So the inputs were
  correctly clear during every unlock attempt and the BCU rejected anyway: `0x83` is this BCU's
  generic "key rejected", not engineIsRunning. The lead is dead; next is **T-34** (a clean
  Nanocom capture of accepted seed→key pairs). Reported back to VittC.

- **2026-12-29 — T-32: the D2Lens BCU seed→key does not unlock our BCU.** VittC's closed-form
  model (D2Lens, GPL-3.0) was ported as `d2diag.bcu.keygen` (both published vectors pass) and
  tried with `tools/bcu_car_test.py unlock`, engine off, node off the bus, one key per session.
  All four byte orders were rejected with the same clean frame `03 7F 27 83 2C`:

  | Seed / key order | Ignition | Seed → key sent | Reply |
  |---|---|---|---|
  | high / high (D2Lens default) | II | `85 2E` → `56 D0` | `7F 27 83` |
  | high / high | off | `93 4A` → `84 19` | `7F 27 83` |
  | high / low (mixed) | off | `D1 7E` → `4D 4C` | `7F 27 83` |
  | low / low | off | `8B 21` → `F9 46` | `7F 27 83` |

  No lockout (`36/37`) after four keys. NRC `0x83` isn't the standard invalidKey (`0x35`), but it
  came back the same in both ignition states and is exactly what the reference tool got on its
  rejected attempt in the 2026-08-09 sniff, so it reads as this BCU's "key rejected". Either our
  BCU is another variant, or the model is incomplete; reported back to VittC with the four pairs.
  Learned on the way, all in `references/valeo_bcu_capabilities.md` ("Car test 2026-12-29"): a
  `27 01` sent straight after the init gets no reply (one ordinary read first fixes it); the BCU
  was silent for a while after an ignition cycle; the interior light goes off for exactly as long
  as a session is open; the settings blocks D2Lens lists (`21 C6, CA, CB, CE`) are locked without
  SecurityAccess, so the configuration can't be mapped until an unlock works; and
  `bcu_car_test.py` had been dropping the fourth data byte of every block since 2026-12-05 (fixed).
- **2026-12-27 — Pumping above 3000 rpm: a failing T-MAP sensor, fixed by replacing it.**
  The second logged drive on 2026-12-26 (`logs/td5_pull_20261226_145522.csv`) caught the
  pumping at 15:08:45. At full pedal above 2800 rpm the ECU's commanded injection jumped between
  41–45 mg/stroke and a fixed **~21–24 mg** in 25 of 87 reads, each time with boost at
  2.31–2.41 bar abs (mean 2.37) and the wastegate duty pulled down, i.e. the ECU's own boost
  limit cutting in and releasing. Commanded fuel falling rules out fuel delivery. In the same
  drive the combined MAP/IAT sensor (C0567) misbehaved badly: MAP read exactly 1.000 bar (the
  substitute value) in 26 of 87 full-load reads and IAT sat at 119.9 °C in 88 % of all reads.
  The decision rule written before the next test: no cuts and a clean sensor after the swap →
  the sensor; a clean sensor but cuts at the same boost → real overboost.
  **Result 2026-12-27** (new MAP/IAT part 35122, faults cleared first,
  `logs/td5_pull_20261227_135644.csv`, 54 full-pedal reads above 2800 rpm, up to 4310 rpm):
  **0 cuts**, MAP never at 1.000, IAT 11–49 °C with no rail reads, boost peaking at
  **2.29 bar abs** (2.1–2.27 at full load) against 2.42 before. The only injection dip is at
  4310 rpm, the rev limiter. So the old sensor read roughly 0.1 bar high and noisy, and that
  tripped the boost limit; turbo and wastegate are fine. The fault memory after the drive was
  not read (the USB cable came out first).
- **2026-12-26 — Pumping above 3000 rpm: not overboost.** First run of `tools/td5_pull_log.py`
  (15 min, 1.7 reads/s, three full-throttle pulls to 3500–4000 rpm). Boost peaked at 2.34 bar
  abs and was steady, injection eased smoothly from ~45 to ~41 mg/stroke with rpm, no fuel cut
  with the pedal held, and "turbocharger over boosting" did not return after the 2026-12-25
  clear. The driver felt no pumping on this drive, so the symptom is intermittent and still
  unexplained; the logger is the tool for the next occurrence. Side finding: the MAF reaches
  the ECU's range limit at full load, see T-31.
- **2026-12-25 — T-01: `21 1C`@4 is the measured MAF.** A new MAF sensor was fitted on the
  reference car. Mac + KKL, engine running from cold, 7 °C air, rpm + the whole `21 1C` block +
  `21 1D` logged in the same cycle, 256 reads. Idle 775 rpm → **63.7 kg/h** (2.09 V), 2103 rpm →
  **211 kg/h** (3.43 V, ≈200 at 2000), r = 0.999 against rpm. That is the decision rule's first
  case: `maf_sensor` (`1C`@4) is belagt on this car too, and `1D`@4 was renamed `air_mass_model`
  with the invented kg/hr scale dropped (raw ~6140 idle, ~6780 at 2100 rpm; r = 0.993 against the
  sensor, unit unknown). Influx field names changed with it: the node now logs `maf_sensor` and
  `air_mass_model`, so the old `maf` (= 1D@4) and `maf_raw` (= 1C@4) series end here. After the
  test the engine faults were cleared (air flow circuit Logged Low, IAT Logged High, overboost
  Logged, bits 15.2/15.6/15.7); only `byte25.bit5` stayed, so it is likely a status bit, not a fault.

- **2026-11-29 — T-16 + T-27: what the BCU gives without auth, and why the lamps are out of
  reach.** Mac + KKL, `tools/bcu_car_test.py`, node off the bus. The BCU (`0x40`, 5-baud) answered
  with the ignition off, in I, in II and with the engine running, without an ignition transition.
  `21 20..29` is live and readable without SecurityAccess: driver door (`21 21` b0.0, kandidat in
  `signals/bcu.json`), the left indicator switch, 12 bits that follow key position I/II, 4 bits set
  with the engine running, and five supply-voltage bytes that rise ~18 % when the alternator
  charges. Handbrake, seat belt and HDC moved nothing. **`21 D8..E9` (and `21 CC`, and
  everything from `21 D4` up) is locked**: the BCU sends a positive frame carrying *the previous
  reply's data*, so it only looks readable. The warning-lamp states (the reference tool's
  Instruments page) are almost certainly there, so **lamp logging from the BCU is blocked** with
  the unknown seed→key, like EKA. The old `21 D8` and `21 21` b4.x mappings were that echo and the
  frame checksum, and have been removed. **Safety finding:** with the engine running, a session
  sometimes blanked the whole cluster except SRS for a couple of seconds (rev counter to 0) and
  stopped a running indicator. The BCU pauses its own work when we talk to it. **Rule: no BCU
  diagnostics with the engine running, never while driving, and no BCU reads in the node.** Not
  known yet: whether it also happens with the engine off, and whether the init or the reads cause
  it. Twice the BCU went silent for ~1 min right after a stimulus. Details and the bit table:
  `references/valeo_bcu_capabilities.md` ("Car test 2026-11-29").

- **2026-11-23 — Windows (FT232R, COM4): Td5 fast init failed every attempt.** Probe at the
  car: the baud-drop pulse measured `low_ms 6.2` and never got `C1` — on Windows `flush()`
  returns before the byte leaves the FTDI, so restoring the baud cut the pulse short. Waiting
  10 bit-times + 4 ms before restoring gave `c1 57 8f` and `50` to `10 A0` on the first try →
  now the Windows path in `SerialTransport.fast_init_low`. The UART-break variant was
  **inconclusive** (the previous session was still open: Td5 answered `7F 82 10` to `82`
  while in session, then `7F 81 10` to the next init). Also fixed: a failed connect leaked
  the serial handle, which Windows (exclusive COM ports) turned into `Access is denied` on
  every retry. Same day, same Windows path: SLABS connected on the first attempt
  (`c1 57 8f`) and read faults + live LIDs, so the Windows pulse is inside the stricter
  Wabco window too. On this second car Td5 `33 C0` and SLABS `1A` both answered
  `7F xx 10`; `verify_ecu.py` now treats those info reads as optional.

- **2026-08-29 — SLABS diagnostics are STANDSTILL-ONLY (does it really die at speed?).** The ESP
  node sampled SLABS while driving 0–71 km/h, logging whether `81 29 F7 81` got a reply. SLABS
  answered `C1` at a standstill right after an ignition cycle, then went **silent the instant the
  car moved** (StartComm only echoed — no `C1`, no `7F 81 10`) and **did not recover when stopped**
  — dead until the next ignition cycle. So it's SLABS suspending diagnostics while the ABS is
  active, not our polling. Live ABS-sensor data while driving is therefore **unreachable over
  K-line** (analog tap needed). The node's SLABS excursion is now gated to `speed < 5 km/h`. See
  `references/slabs_protocol.md`.
- **2026-08-23 — ESP32 K-line node talks to the Td5.** Wiring proven: L9637D VS on pin 7,
  pull-up 510 Ω–1 k is critical, common ground required.
- **2026-08-21 — `accel_way3` moves (0 → 2.23 V).** Pedal track 3 is live; `1B` mapping
  confirmed against the car. (Note: BinOwl's frame-length heuristic labels our 12-byte
  `1B` the "MSB" variant, which disagrees with the Euro-3/NNN reading — harmless for us,
  unresolved in general. See `references/td5_externa_fynd.md`.)
- **2026-08-21/22 — `1D`@15 EGR modulator and `1D`@17 wastegate modulator** confirmed
  across four drives as behaviour (not scale). `1D`@16 is a constant-0 dead byte.
  Scale still `kandidat` → T-02.
- **2026-08-21 — `1D`@6 = injection quantity (mg/stroke), `belagt`,** via deliberate
  overrun lifts: idle 11.1 → load 23.9 → overrun 4.7 (below idle = fuel cut).
- **2026-08-20 — `21 21` = idle-governor error (s16),** ≈0 at idle, grows with engine
  speed. Not a fault.
- **2026-08-19 — SLABS init pulse corrected** (TiniH was ~32 ms instead of 25 ± 1); both
  modules connect reliably. Follow-up on repeatability → T-10.
- **2026-08-18 — the communication link outlives the process.** A run that only talks to
  SLABS is still rejected if a previous run died with the link open — hence the
  best-effort `82` before every init attempt.
- **2026-08-03 — `1A` temperatures and `1C`@0 boost** verified against the car
  (coolant 59.2 °C; boost 1.0 → 1.2 bar). `1A`@8 "ext_temp" is a phantom: the sensor is
  not fitted, so it reads a constant 150.0 °C.

---

## Detailed procedures kept elsewhere

These predate this file and hold step-by-step detail worth keeping. This backlog is the
index; they are the appendices.

- `references/biltest_plan_slabs_bcu.md` — SLABS signals, ABS bleed, BCU probe (full commands)
- `references/fault_read_checklist.md` — per-module fault reading with a reference tool
- `references/final_session_plan.md` — the prioritized reference-tool session
- `references/reference_tool_sniff_plan.md` — sniffing the reference tool
- `references/bcu_sniff_plan.md` — BCU-specific sniffing

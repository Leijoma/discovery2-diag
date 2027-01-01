# Valeo BCU (Discovery 2) — diagnostic capabilities

Functional reference for a future **BCU layer**. Describes *what* the Valeo Body
Control Unit exposes diagnostically — not the raw protocol (address/init unknown).

**Source:** a commercial vendor "Discovery II Valeo BCU ECU Guide" (20 pp.). Facts
compiled into our own structure; no text copied verbatim.

## About the module
The BCU is the D2's central electronics: **lighting, indicators, wipers, locking,
alarm and engine immobiliser**. Sits on the same shared K-line (pin 7). A customized
Valeo unit where much behaviour is governed by **settings** (market adaptation).

## Capabilities

### Read Inputs (live data from sensors/switches)
Side lights, LH/RH indicators, hazards, passenger/driver door switches,
**key lock/unlock** (two switches in the driver's door, also used for EKA entry),
CDL lock/unlock, inertia switch (fuel cut-off/unlock),
**ignition key inserted**, transfer box neutral, reverse switch, and more.

### Settings (read/write configuration)
Courtesy headlamps, electric windows (can be disabled), programmed wash-wipe, autographics,
**odometer error**, key warning (key left in + door open), bulb-failure detection,
alarm disarm behaviour, **EKA option**, passive immobilisation. Can be saved as HTML
and written back.

### Outputs — actuator tests (ON/OFF)
- **Body:** LH/RH indicator enable, front wiper, tail wiper, headlamp power wash,
  heated rear screen, check engine lamp, horn, ignition interlock.
- **Locking/Security:** Lock, Unlock, **Superlock**.

### Key programming / EKA / Utility  (SECURITY-SENSITIVE)
- **Key programming:** learn remote keys/fobs (including an accessory fob).
- **EKA (Emergency Key Access):** four-digit code, **each digit 1–16**. Read/set.
  Used to de-immobilise via the door locks if the remote key fails.
- **Immobiliser:** passive immobilisation (immobilises the engine 30 s after the
  driver's door is opened / 5 min after ignition off), remobilisation via a valid
  unlock or the EKA code. The engine's immobilisation status shows via a security LED.

## Relevance
Reading the BCU gives theft-protection/locking diagnostics and (via EKA/key programming) a way
around immobiliser problems — but is **security-sensitive** (requires a manual mode if
the auto-classifier blocks, cf. Td5 seed/key). The BCU is also the **gateway** on
the K-line bus, so it is central to how the other modules are reached.

## Remaining gap
Address + init type + service bytes for the BCU are unknown → bus scan/research, the same
pattern as SLABS. See `d2_diagnostic_overview.md`.

## Protocol — what we know ahead of the first connection (2026-08-19)

| Item | Value | Confidence |
|---|---|---|
| Diagnostic address | `0x40` | **candidate** — responds to 5-baud slow init with ignition OFF, and the BCU is the only permanently powered D2 module |
| Init | **5-baud slow init**, KWP2000 keybytes `E5 8F`, `~addr` 0xBF | proven from `logs/slow_sweep-*.log` (2/3 complete handshakes) |
| Session frames | unaddressed `<len> <SID> <data…> <cs>` | proven from the sniff 2026-08-09 |
| Keepalive | `02 3E 01 41` — **with sub-byte**, unlike SLABS | proven from the sniff |
| **EKA code** | **`21 CC`** | proven — the frame was sent exactly once under the marker "read set eka" |
| Inputs sweep | `21 D8`–`21 E9`, `21 2C`, `21 2D` | proven from the sniff |
| Settings | `21 C6, C7, CA, CB, CE, D3, D4, D5, D6, D7, EB` | proven from the sniff |
| SecurityAccess | `27 01` seed → `27 02` key | observed early in the session; **unclear whether `21 CC` requires it**, and the seed→key algorithm is unknown |
| EKA response format | four digits 1–16, encoding **unknown** | the sniff's response was corrupt (the KKL as a passive tap loads the bus) |

**Connection procedure:** the BCU enters diagnostic mode on an **ignition transition**
— the reference tool asks the operator to turn the ignition off, press a key, and turn
it on again. `tools/bcu_probe.py` guides through the same sequence.

**Next step:** run `tools/bcu_probe.py --expect <known code>`. With the reference in hand
the script searches for the code in the raw response and determines the encoding (one digit per byte, or two
per byte) instead of guessing. ⚠️ The code is passed as an argument and never stored
here — the repo is public.

## Car test 2026-08-20 — connection CONFIRMED, EKA locked

The first connection to the BCU succeeded (`tools/bcu_probe.py`):

- **Address `0x40`, 5-baud slow init, keybytes `E5 8F`** — exactly as the address hunt
  2026-08-05 predicted. `0x40 = BCU` is therefore no longer a guess.
- **EKA (`21 CC`) is gated behind SecurityAccess.** Without unlock the BCU responds with a
  fixed placeholder `11 99 07 01` — identical on all `1A xx` options AND on
  `21 CC`. The reference (EKA XXXX) was not in it, in any encoding. The frames are valid
  (checksums match), so it is a deliberately locked response, not noise.
- The sniff 2026-08-09 shows that the reference tool does `27 01` → `27 02` immediately
  after connecting, before every read. We skip it.

**Blocker:** the Valeo BCU seed→key algorithm is unknown. The Td5's keygen (ported from
td5keygen) does not apply here. The next step is research (community/reference tool-a commercial tool) or
collecting seed→key pairs to reverse-engineer. The probe now always captures a fresh
seed via `27 01` so we have data.

**Sniffed pair (one session, the seed rotates per session so it won't unlock a new one):**
`27 01` → response with seed, `27 02 4b 5c d4 82 f7 82` = key (6 bytes). Located in
`logs/faultread-20260809-2.log` t≈60 s.

## SecurityAccess research 2026-08-20 (PROVEN protocol, BLOCKED algorithm)

**The protocol is solved and verified against the logs.** The BCU uses standard KWP2000
SecurityAccess (0x27), gated in front of the EKA read:

| Step | Bytes | Source |
|---|---|---|
| Request seed | `02 27 01 2a` | `faultread-20260809-4.log` @574038 |
| Seed response | `04 67 01 EB CD a4` (seed = `EB CD`) | same |
| Send key | `04 27 02 C0 10 fd` (key = `C0 10`) | @574168 |
| **DENIED** | `7F 27 83` (NRC 0x83) | same |
| Successful key (other session) | `27 02 4B 5C` → then read `21 D8…` | `-2.log` @60031 |
| Key (other session) | `27 02 4A 8A` | `-4.log` @621153 |

**The algorithm `key = f(seed)` is unknown and CANNOT be reverse-engineered from our data:**
- The Td5 keygen doesn't match: `td5keygen(EB CD) = 04 2f`, not `C0 10`. A different algorithm.
- No public Valeo/Discovery 2 BCU algorithm found (the reference tool guide documents
  functions, not low-level SA; no github keygen like td5keygen exists).
- **All the seed→key pairs we have are corrupt or incomplete:**
  - `4A 8A`: the seed response was never captured (the passive tap dropped the frame).
  - `4B 5C`: seed = `86 f7 81 f0 86 f8`, not even a valid `04 67 01` frame (more than a bit-7 error).
  - `EB CD → C0 10`: the seed frame's cs is bit-7 corrupt (`a4` should be `24`), and denied.
- The passive KKL tap loads the bus → the BCU's RX frames get bit-7-flipped and dropped.
  **Clean pairs require that WE are master** (as in our slow-init capture) — but we can only
  send seeds, not compute keys. Generating clean pairs requires a tool that KNOWS the
  algorithm (the reference tool), which we don't have.

**Conclusion:** EKA via SecurityAccess is blocked until either (a) the algorithm
is found publicly, or (b) clean seed→key pairs can be generated with a working tool.
We do NOT need to read EKA — the code is already known and stored in the sister project. Pure
protocol scaffolding (`request_seed` exists in KWP2000; a `security_access(key_fn)`
can be added) is cheap to have ready if the algorithm turns up.

**Read-only next time in the car (safe, without guessing keys):** run `27 01` repeatedly
and note whether the seed changes per request / per ignition cycle / whether an already unlocked
BCU gives a fixed seed. Characterizes SA without touching protected writes.

## Seed characterization 2026-08-20 (DEFINITIVE: the seed rolls, EKA blocked)

Ran `bcu_probe --no-prompt` three times in a row and captured clean seeds as master
(not a passive tap → no bit errors). The raw log is unambiguous:

```
session 1:  27 01 → 04 67 01 AF 18 33   → seed = AF 18  (33 = additive cs)
            21 CC → 06 61 CC AF 18 33 01 2E   → returns the SEED, not EKA
session 2:  27 01 → 04 67 01 4A 4D 03   → seed = 4A 4D
            21 CC → 06 61 CC 4A 4D 03 01 CE
```

**Three proven findings:**
1. **The seed is 2 bytes and ROLLS per session** (AF 18 → 4A 4D). Standard anti-replay.
2. **`21 CC` without SecurityAccess returns the current SEED** (+ its checksum
   + `01`), NOT the EKA code. That explains the earlier "placeholder" `11 99 07 01`
   (2026-08-19 morning) — it was just that session's seed.
3. `1A xx` returns a fixed identity/status block (`11 99 07 01 01 01 01 0a eb`),
   the same every time.
4. Init is a bit unstable: 1 timeout of 4 attempts, and one session where 1A/27 01 didn't
   respond. Connects usually but not always (cf. SLABS/airbag init sensitivity).

**Consequence — EKA-via-SA is definitively blocked:**
- Rolling seed → an old seed→key pair can never unlock a new session.
- Reverse-engineering `key = f(seed)` requires MANY fresh (seed, key) pairs, and
  the key can only be obtained from a tool that already knows the algorithm (the reference tool). We can
  capture as many seeds as we like, but no keys.
- Brute force is inappropriate (rolling seed + likely attempt counter/lockout).
- **Conclusion: stop chasing EKA via SecurityAccess.** The code is known and stored in
  the sister project. The protocol is fully documented here should it ever be
  needed; the only thing missing is `f(seed)`, which cannot be derived from our data.


## Read-only auth-boundary — the open question (test T-16)

Everything above settled *EKA*: it is gated behind SecurityAccess, the seed rolls, the
seed→key is unknown, and we have stopped chasing it. What is **not** settled is how much
of the *rest* of the BCU is readable without auth. The reference tool ran SecurityAccess
before every read (2026-08-09 sniff), so the sniff cannot distinguish "needs auth" from
"the tool always authed". We have only ever probed `1A xx` (fixed identity block) and
`21 CC` (returns the rolling seed) unauthenticated — never the live inputs or settings.

**Hypothesis worth a cheap read-only test:** only EKA/key-programming is gated, and the
input/lighting/door LIDs (`21 D8..E9`, `21 2C`, `21 2D`) read fine without a key. If so,
the BCU gives us live body data (door states, key-in, locking, indicators) for the
dashboard at zero auth cost.

**Tool:** `tools/bcu_scan.py` (read-only; replaces the removed `bcu_probe.py`). It sweeps
the known LID set twice in shuffled order and classifies each response into
DATA / SEED-DECOY / DENIED / NRC / NO-RESPONSE / INCONSISTENT, flags the `21 CC` seed
decoy against a freshly fetched seed, and with `--stimulus` runs a differential (change
one input → see which LIDs' bytes move) to prove a positive response is *real* live data
and not a placeholder. It sends only `21`/`1A`/`27 01` — no writes, no key, no actuators.

Fill in after the next session:

| LID(s) | Role | Bucket (no auth) | Moves on stimulus? | Conclusion |
|---|---|---|---|---|
| `21 00..1F` | — | NRC `7F 21 81` | n/a | not supported |
| `21 20..29` | live inputs + supply voltages | DATA | **yes** (door, key position, engine running, indicator) | readable without auth (2026-11-29) |
| `21 2A` | ? | DATA (`84/85 86 FF FF`) | not seen | real, constant so far |
| `21 2B..BF` | — | ECHO | n/a | echo of the previous reply (see below) |
| `21 C0..D3` | settings / identity | mixed | not tested | partly DATA, partly locked — see "Car test 2026-12-29" |
| `21 D4..FF` incl. **`21 D8..E9`** | inputs per the sniff | **ECHO** | n/a | **locked**: echoes the previous reply |
| `21 CC` | EKA | ECHO | n/a | the "seed decoy" was this echo (it followed `27 01`) |
| `1A 80..9B` | identity | DATA (known, fixed) | n/a | `11 99 07 01 01 01 01 0a eb` |


## Car test 2026-11-29 — what reads without auth, and a BCU that stops working (T-27)

Mac + KKL, `tools/bcu_car_test.py`, new battery, the node off the bus. Raw logs:
`logs/bcu_car_20261129-*.raw.log`, snapshots `logs/bcu_snap_20261129-*.json`.

**Connection.** `0x40` 5-baud init (`55 E5 8F`, `~KW2 70`, `~addr BF`) worked with the ignition
**off**, in position I, in II and with the **engine running**, with no ignition transition. Init
2.9 s, one `21 xx` read ~0.13 s. Twice the init succeeded and then nothing answered (not even
`82`) for ~1–1.5 min. Both times came right after a stimulus (driver door opened; HDC off).

**Locked LIDs echo the previous reply.** A `21 xx` the BCU won't give out still gets a
*positive* frame, `06 61 <lid> …`, carrying the data of **the previous response**:
`21 20 → 01 11 20 00`, then `21 D8 → 01 11 20 00`; `21 C3 → e1 00 05 01`, then
`21 D8 → e1 00 05 01`. That is true for `21 D8..E9` (the reference tool's input sweep, which it
only does after SecurityAccess) and `21 CC` (the "seed decoy" of 2026-08-20 was this echo of
the `27 01` reply). So `D8..E9` is **locked**, it only *looks* readable, and the reference
tool's Instruments page (the warning-lamp states) is almost certainly there. Any reader must
treat "same bytes as the previous LID" as no data. The old `bcu.json` fields on `21 D8` came
from this echo and have been removed.

**The tolerant read keeps the checksum.** `read_local` returns `d0..d3 <cs>`, so the last byte
is the checksum, not data. The `21 21 b4.x` "driver door" fields were checksum bits (removed).

**`21 20..29` (4 data bytes each), seen moving:**

| Bit / byte | Follows | Evidence |
|---|---|---|
| `21 21` b0.0 | **driver door** (1 = open) | both directions, one session → kandidat |
| `21 20` b0.5, `21 24` b0.6, b0.7 | **left indicator switch on** | steady over both passes, so the stalk, not the flashing lamp |
| `21 21` b1.0, b2.1, b2.2; `21 22` b2.1, b3.5, b3.7; `21 23` b0.0, b0.6, b2.0; `21 24` b1.0, b3.7; `21 25` b1.3 | **key position II vs I** (all 12 reversible) | II → I → II |
| `21 24` b0.4, `21 25` b0.3, b0.4, `21 26` b3.4 | **engine running** — proven (T-35, 2026-12-30) | clear at key I and II with the engine off, all four set when idling; oil-pressure / D+ / engine-running group |
| `21 21` b0.7 | ? one read during the HDC press | not repeated |
| `21 27` b0, `21 29` b0 | supply, always fed | ~0x6F at rest → 0x83 running (+18 %) |
| `21 27` b2 | supply, always fed, other scale | 0x3F → 0x4A running |
| `21 28` b1, `21 29` b2 | supply fed in **position II only** | 0x66 → **0x04/0x01** in I → 0x7B/0x7F running |

At ~12.5 V for 0x70 the scale would be ~0.11 V/count (the reference tool's Power Distribution
page shows "IDM battery", "BCU switch power" and "BCU relay power"). Calibrate with a meter
before calling them volts. Handbrake, seat belt and HDC moved nothing in `21 20..29`.

**⚠️ A diagnostic connection disturbs the BCU's normal work.** With the engine running, during
a snapshot (init + ~8 s of reads) the **whole instrument pack except the SRS lamp went dark for
a couple of seconds** and the rev counter dropped to 0; a running **indicator stopped flashing**
and then started again. The engine kept running. It happened several times, not on every read.
The indicators and the cluster are BCU functions, and the SRS lamp is driven by the airbag ECU,
so the BCU itself pauses (enters a diagnostic mode, or resets) when we talk to it. That is
probably why the reference tool asks for an ignition transition. **Rule: no BCU diagnostics
with the engine running, and never while driving** (indicators, lights, wipers and the
immobiliser are BCU functions). Not yet known: whether it happens with the engine off, and
whether it is the 5-baud init or the reads that trigger it.

## Car test 2026-12-29 — D2Lens seed→key (T-32), session side effects, settings blocks

Mac + KKL, node off the bus (bus checked silent first), engine off, `tools/bcu_car_test.py`.
Raw logs `logs/bcu_car_20261229-*.raw.log`, `logs/bcu_settings_20261229-105957.*`.

**SecurityAccess.** The D2Lens model (`d2diag.bcu.keygen`) was rejected in all four byte orders
with `03 7F 27 83 2C`, in ignition II and with the ignition off. Table and conclusion in the test
plan (Resolved, T-32). `7F 27 83` is the same frame the reference tool got on its *rejected*
attempt on 2026-08-09: what the passive sniff showed as `83 7f 27 83 2c` was this frame with the
length byte bit-flipped. So `0x83` is this BCU's rejection, not a state condition. No attempt
counter tripped after four keys.

**Timing.** A `27 01` sent ~0.15 s after the 5-baud init got no reply at all, while the same
session answered a `21 20` read and every later seed request. One ordinary read and a 0.3 s pause
before `27 01` fixed it (now in the tool). Right after an ignition cycle the BCU completed the
init but answered nothing else, like the ~1 min silences after a stimulus on 2026-11-29. Seed
requests without a key were answered with a fresh seed each time (`90 54`, `24 D1`, `43 11`).

**A session suspends the BCU's outputs, engine off too.** With the interior light on, a phased
session with spoken cues showed: light **off** right after the init, off through reads and a
seed request, **on** again right after `82`. Combined with the 2026-11-29 cluster blackout, the
BCU suspends what it drives for exactly as long as a diagnostic session is open. Harmless with the
engine off; it's the reason for the no-BCU-while-driving rule.

**Settings blocks `21 C0..D3` without SecurityAccess** (ignition off, four data bytes, read twice;
`21 CC` was read by mistake as part of the range and returned an echo, no EKA):

| LID | Data | Note |
|---|---|---|
| `C0` | `01 00 00 7F/7E` | last byte changed between the two passes (counter?) |
| `C1`, `C2`, `C4`–`C6`, `C8` | `00 00 00 00` | zeros |
| `C3` | `00 00 00 04` | (`E1 00 05 01` on 2026-11-29 with the ignition on) |
| `C7` | `0F 03 00 00` | |
| `C9` | `03 08 00 00` | |
| `CA`–`CE` | `03 08 00 00` | identical to `C9` = echo, locked (`CC` is EKA) |
| `CF` | `03 05 07 09` | |
| `D0` | `0D 42 42 55` | |
| `D1` | `25 11 99 55` | `25 11 99` reads like a date, 1999-11-25 (kandidat) |
| `D2` | `07 01 01 01` | |
| `D3` | `01 0A EB DF` | |

The settings blocks D2Lens names (`C6, CA, CB, CE`, plus `D4..D7`, `EA`, `EB`) give zeros or an
echo here. After the reference tool's unlock on 2026-08-09 the same reads returned non-zero data,
so **the configuration sits behind SecurityAccess**. The identity answer of `1A 80..9B`
(`11 99 07 01 01 01 01 0A EB`, previously called a fixed placeholder) is exactly `D1[1..2]` +
`D2` + `D3[0..2]`, so it's real identity data (date and version digits, kandidat), not a
placeholder.


## Car test 2026-12-30 — key positions and the 0x83 NRC (T-35)

VittC (D2Lens) read the unlock rejection `7F 27 83` as UDS `engineIsRunning`. Tested with
`tools/bcu_car_test.py keypos` (one key per position, engine off, node off the bus):

- **Key off (position 0): the BCU does not answer the 5-baud init at all** — it is asleep. It
  only connects in positions I and II. (In 2026-11-29 "ignition off" meant the key still in, not
  position 0.)
- **Positions I and II both reject with the same `7F 27 83`** on fresh seeds (`ce 39`, `f7 d8`),
  so the key position does not change the rejection.
- The engine-running candidate bits (`21 24` b0.4, `21 25` b0.3/b0.4, `21 26` b3.4) were **clear**
  in both positions with the engine off, and a read-only `snap` while idling confirmed all four
  **set** when the engine runs. So the BCU was correctly *not* seeing "engine running" during the
  unlock attempts and rejected anyway.

**Conclusion:** `0x83` is this BCU's generic "key rejected", not engineIsRunning. The engine-
running input group is now proven (promoted above). Next: T-34, a clean Nanocom capture.

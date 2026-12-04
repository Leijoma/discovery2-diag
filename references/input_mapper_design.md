# Interactive input mapper — design (plan before code)

Status: **design only, not built.** This document is the plan for a guided tool that turns
*documented names* into *proven bits* by differential mapping on a live bus. Decide the open
questions here before writing code.

## Why

Several modules expose switch / input / settings LIDs whose **names** are documented but whose
**raw `LID:byte.bit` mapping** is not:

- **BCU** inputs `21 D8`–`21 E9`, `21 2C`/`21 2D`, and the undocumented block `21 20`–`21 29`;
  settings `21 C6`–`21 EB` (see `valeo_bcu_capabilities.md`).
- **TD5** switch bitfields `21 1E`/`1F`/`20`/`36` (see `td5-input-lids-decode`).
- **SLABS** switch/valve bits.

Turning a documented name ("driver door switch") into a stored signal needs a differential map:
capture a baseline, toggle the physical input, diff the bytes. Done by hand on a *live* bus this
is error-prone — counters, voltages and timers change on their own and drown the real bit. This
tool **guides** the toggle loop and **de-noises** the diff, then writes confirmed bits to the
signal store as `kandidat`. It is module-agnostic: any bitfield LID on any module.

## Interaction models (we want both)

### A. Wiggle-watch — discovery
A live bit-matrix on screen. The operator physically toggles something (open/close a door, turn
the key) and **the cell that changes flashes**. No pre-naming: you *see* what moves, then label
it. Fastest way to find unknown bits.

### B. Guided A-B-A — proof
For a specific named input, walk a scripted toggle and require the bit to track **every**
transition:

```
1. "Make sure DRIVER DOOR is CLOSED.  [Enter]"   -> baseline A
2. "Open the driver door.             [Enter]"   -> active   B
3. "Close it again.                   [Enter]"   -> confirm  A'
   => a bit that went 0->1->0 across A,B,A' is the driver door.
```

A-B-A (or A-B-A-B) is the core idea: a bit that follows every transition is proven; a bit that
changes only once may be coincidence. This mode writes the result to the store.

## The hard part: signal vs noise

This is ~80% of the value. Without it the tool is unusable on a live bus.

1. **Multi-sample per state.** Read the LID set K times (e.g. 5–10) per state; take the **mode**
   per byte. Filters read jitter from the cheap K-line link.
2. **Auto-mask volatile bytes.** Before any toggle, hold a quiet baseline for a few seconds while
   the operator touches nothing. Any byte that changes on its own is a counter / analog value →
   **masked and hidden** from every subsequent diff.
3. **Flag only** bits that are **stable within a state** but **differ between states**, excluding
   masked bytes.
4. **A-B-A confirmation** rejects coincidental one-off changes.

## Architecture (reuse, don't rebuild)

- **`sniff/automap.py` is already the differential mapper** — it consumes
  `EcuSession.read_block(lids) -> {lid_hex: bytes}`. This tool is an **interactive front-end +
  noise mask + A-B-A logic** on top of that shape, not a new mapper.
- **Signal store + `upsert_field`** to write proven bits as `kandidat` (never hand-paste `Signal(...)`).
- **Transport-agnostic**: the same mapper runs over KKL (`SerialTransport`) or the ESP in cable
  mode (`EspTransport`). BCU/airbag need slow init (already on both paths); no new transport work.

### Proposed shape

A `Mapper` that holds the module session and polls a configured LID set at ~1–2 Hz, plus three
primitives the front-ends drive:

- `stable(state) -> {lid: mode_bytes}` — sample K frames, mode per byte, mark volatile bytes.
- `diff(a, b) -> [ (lid, offset, bit, from, to) ]` — bits stable-in-both, differ, minus masked.
- `record(name, bits)` — `upsert_field` into `<module>.json`.

Front-end (web or CLI) only drives the A-B-A flow and the wiggle view over those three.

## Form factor & session owner — DECIDED

**The host (Mac/Pi) owns the mapping session; the ESP firmware stays clean.** All mapping
intelligence lives on the host and drives the bus over a swappable transport (KKL
`SerialTransport` **or** the ESP in cable mode via `EspTransport`). The ESP is *not* given a
"map mode" — it stays a dumb cable + the TD5 logger. This matches the 3-layer split (comms on the
device, interpretation + consumers on the host) and keeps all the flexibility — big screen, full
Python, fast iteration, no reflashing — on the host.

Rationale (Magnus, 2026-08-27): the Mac is more flexible and has a large screen; adding slow-init
polling + a bit-matrix to the node would bloat firmware we deliberately keep minimal.

**UI:** extend the **existing web dashboard's map mode** (`web/server.py` `/admin` +
`dashboard_v2` already carry mapping tabs), served by the host — so one UI works both on the Mac's
big screen *and* on the phone on the same network (detail-on-desk and one-handed-in-car from the
same code). A thin `tools/map_inputs.py` CLI is the quickest first cut for bench work.

## Data model / output

Each confirmed bit → `upsert_field` on `<module>.json`:

```
{ lid, offset, kind: "bit", bit_index, name, konfidens: "kandidat",
  note: "differential: <input>, off->on->off, the reference car <date>" }
```

- Start every mapping as `kandidat`. Promote to `belagt` only after independent re-confirmation in
  a separate session (keep the `belagt`/`kandidat` distinction honest — it propagates to the UI).
- Record the exact toggle procedure + date + reg in the note (ground truth, like the VIN/EKA trick).

## Session / polling notes

- **Light polling** for fragile modules (SLABS-style): few LIDs, ~1 Hz, keepalive — block-reads
  each cycle killed the SLABS session. BCU should be treated the same until proven otherwise.
- **BCU connect quirk**: enters diagnostic mode on an **ignition transition**; needs the right
  key position. Bake the "cycle the ignition" prompt into the connect step.
- **Clean teardown**: end with `endSession`/`release` (StopDiagnosticSession + StopCommunication),
  or the ECU stays stuck (proven on the node — the `20`+`82` fix).

## Safety / guardrails

- **Read-only.** Mapping sends only `21 xx` reads — **never** a `3B` write or any actuator command.
- **Never write to the ECU** during mapping.
- **EKA / PII**: never capture or store the EKA LID (`21 CC`) value; redact it (the code already
  lives in the sister project, and the value is dual-use immobiliser material).

## Outputs — a separate, guarded track (NOT this tool)

Mapping outputs means sending **writes** (actuator tests) — the opposite of the read-only input
mapper. Feasibility splits by module:

- **BCU body/exterior lamps** (LH/RH indicators, front/tail wiper, headlamp power wash, heated
  rear screen, horn, ignition interlock): **BLOCKED.** They sit behind the BCU's four
  WriteLocalIdentifier banks, gated by **SecurityAccess (`27`)**. The BCU seed→key algorithm is
  **unknown** and can't be derived from our captures — a wrong key returns `7F 27 83` (DENIED) and
  the Td5 keygen doesn't match. We can't send the write at all, and the bank/bit→output mapping is
  open too. Path forward: collect seed/key pairs from a reference tool and derive the algorithm;
  **do not brute-force** (NRC `0x83` implies an attempt counter / lockout). See
  `valeo_bcu_capabilities.md`.
- **TD5 cluster outputs** (MIL lamp `30 A2`, rev counter `30 B7`, temp gauge `30 BA`, fuel pump
  `30 A1`, glow plugs `30 B3`, …): **reachable** — service `0x30` InputOutputControl, and we have
  the TD5 session + seed/key. Tagged "experimental"; a guarded *blink-and-observe* is exactly how
  they get promoted to "verified".
- **SLABS outputs**: already **verified** (ABS / air-suspension actuator tests, `0x31`).

So "blink one at a time, map what lights" is feasible for **TD5 cluster outputs** (and SLABS is
done), but **not for BCU body lamps** until the seed→key is solved. Any output tool is write-side:
behind **explicit confirmation, stationary + ignition on**, warn on risky actuators
(injectors/pump) — a different, guarded tool from the passive input mapper.

## Phased build plan (when we do it)

1. **Bench CLI** — `Mapper` (stable/diff/record) + A-B-A flow + volatile-byte mask, over cable/KKL,
   writing `kandidat` to `bcu.json`. Prove the de-noising on a known input (driver door).
2. **Web map mode** — extend the existing host dashboard: live bit-matrix that flashes changed
   cells, tap-to-label, the A-B-A flow. Host-served, usable on the big screen and the phone.

*No ESP firmware work in either phase — the node stays a clean cable + logger.*

## Open questions to settle first

- ~~Session owner~~ — **DECIDED: host-driven (Mac/Pi), ESP firmware stays clean.**
- How to present **multi-bit** inputs (e.g. a 3-position switch spanning several bits).
- Inputs that need the **engine running / ignition on** — how to script those safely.
- Promotion rule `kandidat -> belagt` (how many independent confirmations).

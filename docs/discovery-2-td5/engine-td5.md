# Td5 Engine ECU (Lucas / Motorola)

The Td5's engine management is a **Lucas (Motorola-based) ECU** on the K-line at
**diagnostic address 0x13**. It is the best-understood module on the car: live
data, fault codes, immobiliser status and output/actuator tests are all working and
verified on the reference car.

Confidence tags follow [the hub legend](../README.md): 🟢 Proven (verified on the
car), 🟡 Assumed (derived/matched, unverified), 🔴 Unknown (open).

## Connection & security

| Step | Bytes | Confidence | Evidence |
|---|---|---|---|
| Fast init (StartCommunication) | addressed `81 13 F7 81 …`, expect `C1` | 🟢 | Connects reliably after the init-pulse fix; see [kline-protocol.md](kline-protocol.md) |
| StartDiagnosticSession | `10 A0` | 🟢 | Td5 diagnostic session 0xA0 |
| SecurityAccess — request seed | `27 01` → `67 01 <seed_hi> <seed_lo>` | 🟢 | |
| SecurityAccess — send key | `27 02 <key_hi> <key_lo>` → `67 02` | 🟢 | Key = LFSR seed→key (taps at bits 1,2,8,9), ported from `td5keygen` (BSD-2) |

After the key is accepted the ECU is unlocked and `21 xx` reads work. The whole
sequence is wrapped in a tolerant retry (`EcuSession._establish`).

### Immobiliser / security status 🟢

Read-only status of the immobiliser handshake, equivalent to the factory tool's
"GET SECURITY STATUS":

| Action | Bytes | Meaning |
|---|---|---|
| Start routine | `31 C0` | start the security-status routine |
| Read result | `33 C0` → `… <status>` | **status byte `0x03` = not immobilised** |

Proven on the reference car (status = 0x03). We deliberately do **not** implement "learn
security code" — that is a state-changing routine and out of scope for a read-only
tool.

## Live parameters (ReadDataByLocalIdentifier `21 xx`)

Offsets are into the data field returned after the echoed identifier. Scale/bias:
`value = raw × scale + bias`. Temperatures are Kelvin×10 (`raw × 0.1 − 273.2`).

| Signal | LID@offset | type × scale | Unit | Confidence | Normal range |
|---|---|---|---|---|---|
| rpm | 21 09@0 | u16 ×1.0 | rpm | 🟢 | 0–4800 |
| speed | 21 0D@0 | u8 ×1.0 | km/h | 🟢 | 0–200 |
| battery | 21 10@0 | u16 ×0.001 | V | 🟢 | 11.5–15.5 |
| coolant_temp | 21 1A@0 | u16 ×0.1 −273.2 | °C | 🟢 | −40–105 |
| air_temp (IAT) | 21 1A@4 | u16 ×0.1 −273.2 | °C | 🟢 | −30–80 |
| ext_temp | 21 1A@8 | u16 ×0.1 −273.2 | °C | 🟡 | see note ⚠️ |
| fuel_temp | 21 1A@12 | u16 ×0.1 −273.2 | °C | 🟢 | −30–90 |
| accel_way1 | 21 1B@0 | u16 ×0.001 | V | 🟢 | 0–5.1 |
| accel_way2 | 21 1B@2 | u16 ×0.001 | V | 🟢 | 0–5.1 |
| accel_way3 | 21 1B@4 | u16 ×0.001 | V | 🟢 | 0–5.1 (Euro 3 only) |
| accel_supply | 21 1B@6 | u16 ×0.001 | V | 🟢 | 4.9–5.1 |
| manifold_press (MAP/boost) | 21 1C@0 | u16 ×0.0001 | bar | 🟢 | 0.8–2.6 |
| **maf_sensor (mass air flow)** | **21 1C@4** | **u16 ×0.1** | **kg/h** | 🟢 | **55–65 idle → 185–200 @2000** |
| maf_sensor_v | 21 1C@6 | u16 ×0.001 | V | 🟡 | ~2.1 idle → ~3.4 @2100 |
| air_mass_model | 21 1D@4 | u16, raw | — | 🟡 | ECU air-mass value, not kg/h |
| injection_qty | 21 1D@6 | u16 ×0.01 | mg/stroke | 🟢 | 11 idle · 24 load · 4.7 overrun (fuel cut) — scale ×0.01 🟡 |
| rpm_error | 21 21@0 | s16 ×1.0 | rpm | 🟢 | −300–300 (idle only) |
| ambient_press_1 | 21 23@0 | u16 ×0.0001 | bar | 🟢 | 0.8–1.1 |
| ambient_press_2 | 21 23@2 | u16 ×0.0001 | bar | 🟢 | 0.8–1.1 |
| balance_1…5 (cylinder) | 21 40@0,2,4,6,8 | s16 ×1.0 | — | 🟢 | −12–12 |

### MAF — the sensor is `21 1C`@4 (Proven 🟢, 2026-12-25)

The hot-film MAF sensor reads at **`21 1C`@4, u16 ×0.1 kg/h**, with its signal voltage at
`@6` (u16 mV, 🟡). Proven on the reference car right after a new sensor was fitted (test T-01):
idle 775 rpm → **63.7 kg/h** (2.09 V), 2103 rpm → **211 kg/h** (3.43 V), r = 0.999 against rpm
over 256 reads. That matches the published Td5 reference ranges (idle 55–65, 2000 rpm 185–200)
and a second D2 Td5 (D2-JW: idle 47.8, 2600 rpm 215 kg/h). BinOwl_Td5Gauge names the same
offset and scale.

**Top of the range (2026-12-26, open as test T-31).** At full load above ~3600 rpm the
replacement sensor on the reference car (Delphi AF10253-12B1) reaches **~4.95–5.0 V** on `@6`.
From there the ECU reports **0 kg/h** on `@4` and logs *air flow circuit (Logged High)*, while
injection carries on from a substitute value. So a `maf_sensor` of 0 together with a high
`maf_sensor_v` under load means "out of range high", not a dead sensor. Whether an OE sensor
also gets there, or the Delphi part reads high, is not settled yet.

**History, so nobody repeats it.** The old sensor on the reference car was dead: `1C`@4 read 0
with "air flow circuit" current. With nothing at `1C`@4, an air-mass-like value in `21 1D` was
taken for the MAF and given a scale fitted to forum ranges. That value (`21 1D`@4, now
`air_mass_model`) is the ECU's own air-mass figure. It tracks load (r = 0.95 vs rpm×MAP,
r = 0.993 vs the new sensor) but isn't kg/h: raw ~6140 at idle and ~6780 at 2100 rpm, while the
sensor goes 64 → 211 kg/h. What its unit is stays open.

### ⚠️ ext_temp is a phantom 🟡→ghost

`21 1A@8` decodes to a constant **150.0 °C** (`raw = 0x1088`). There is **no
external-temperature sensor on the Td5 ECU** — real ambient (~17 °C, confirmed in
the car 2026-08-21) is measured by the instrument cluster via the BCU, not the
engine ECU. The 150 °C is meaningless; the tool flags it as *suspect* (limits
−40…50) so it shows struck-through rather than as a real temperature. In Td5 terms
"ambient temperature" = the airbox/intake air = **air_temp (IAT)**, and "ambient
pressure" = **ambient_press** (barometric).

## Outputs / actuator tests (InputOutputControl `0x30`) 🟢

Frame `30 <LID> <state…>`, positive response `0x70`. **Run stationary, ignition on,
engine off, behind explicit confirmation** — these energise real hardware.

| Output | Bytes |
|---|---|
| Fuel pump | `30 A1 FF` |
| MIL lamp | `30 A2 FF` |
| A/C clutch | `30 A3 FF` |
| A/C fan | `30 A4 FF` |
| Glow plugs | `30 B3 FF` |
| Rev-counter sweep | `30 B7 FF` |
| Temp-gauge sweep | `30 BA FF` |
| EGR modulator (PWM) | `30 BD FF 00 FA 13 88` |
| Wastegate modulator (PWM) | `30 BE FF 00 0A 13 88` | 🟡 (from Ekaitza captures; not yet run from our code) |

**Injector cut / balance test** (StartRoutine `0x31`): `31 C2 01` … `31 C2 05` for
cylinders 1–5, response `0x71`. 🟢 (implemented as `injector_pulse`).

## Fault codes

Read with `21 3B` — **210 raw-mapped bits**, indexed `byte×8 + bit`. Clear with
StartRoutine `0xDD` + 18×`00` (expect a delayed ~300 ms `54` ack). See
[fault-codes.md](fault-codes.md) for the table and the reference car's baseline (the real
faults were `001-07` EGR vacuum module and `004-01` inlet-air-temp circuit).

## Full-coverage polling

To avoid missing fields like MAF again, the tool raw-logs **every LID the factory
tool polls**, including unmapped ones. Beyond the mapped set it reads `1E, 1F, 20`
(confirmed responders) and candidate `37, 38` (EGR / wastegate position, from
SimonRafferty — 🟡 unverified) every cycle, so any unknown field can be found from
an ordinary drive log with `tools/raw_analyze.py`.

## Open questions 🔴

| Item | What we know | Needed |
|---|---|---|
| ~~Injection quantity~~ **(resolved 🟢)** | `21 1D@6` u16 ÷100 → mg/stroke, **proven** by deliberate overrun lift-offs (2026-08-21): 11 idle / 24 load / **4.7 overrun** (fuel cut). Drives a live **fuel computer** (fuel_rate L/h, momentary/trip/lifetime economy); validated ~7.6 L/100 km. Only the ×0.01 *scale* stays 🟡 (forum-matched, not factory-cross-read). | — |
| ~~EGR / wastegate position 37/38~~ **(resolved 🔴)** | `21 37 / 21 38` do **not** respond on the reference car — SimonRafferty's LIDs don't apply here. `21 20` is a constant too (not injection, contra SimonRafferty). | — |
| Digital inputs / switches **(partial 🟡)** | `21 1E` confirmed to carry switch bits; **`1E` byte0 bit0 = brake pedal** (proven — activated at every stop, 2026-08-21). `21 36` now polled too (second switch block per Ekaitza). A/C / handbrake / clutch not yet pinned. | A **dedicated stationary capture** (one switch at a time, no driving) to map each remaining bit cleanly. |
| VIN / ECU identity | `1A 87` VIN, `1A 9A` ECU type (from Ekaitza). | Add the read; confirm the format. |
| Other `1D` / `1E` / `1F` / `20` bytes | Respond and some move with rpm. | Map against known values. |
| `air_mass_model` (1D@4) unit | ECU air-mass value, tracks load, not kg/h. | Find its unit (per stroke? EGR target?). |

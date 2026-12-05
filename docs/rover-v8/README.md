# Rover V8 platforms — roadmap (not started)

Placeholder for extending this knowledge base to the **Rover V8** engine-management
families found in Discovery 1/2, Range Rover Classic/P38, and Defender. Nothing here
is verified yet — this page exists to frame the work and collect pointers.

Confidence tags: 🟢 Proven · 🟡 Assumed · 🔴 Unknown ([legend](../README.md)).
Everything below is currently 🔴.

## The three eras

| System | Era / fitment | Interface | Notes |
|---|---|---|---|
| **Lucas 14CUX** | early Rover V8 EFI (RR Classic, Disco 1, Defender) | serial memory-read protocol (**not** KWP2000) | No seed/key, no `21 xx`; reads ECU RAM directly. Reference: `colinbourassa/libcomm14cux` (protocol facts only). |
| **GEMS** | mid-90s V8 (Disco 1, P38, RR Classic late) | K-line, ISO 9141-2 | 5-baud slow init; simpler command/response than KWP2000. |
| **Bosch Motronic M5.2.1** | Disco 2 V8 1999–2004, P38 4.0/4.6 1999–2002 | K-line (per Land Rover's OBD document); init and LR services **unknown** | Probably the closest to our Td5 work, if it turns out to be K-line/KWP2000. Unproven. |

## Bosch Motronic M5.2.1: what is known (2026-11-25)

Mostly 🟡 or 🔴. **First car read 2026-12-03 (a tester's D2 V8):** generic OBD answers over
**ISO 9141-2** (5-baud 0x33, key bytes `08 08`). The engine ECU replies as **0x12**, with a full
emission PID set incl. MAF, both banks' trims and four O2 sensors. A second source, **0x18**
(gearbox address), answers with rpm/speed/load/TPS. KWP2000 fast init and DS2 are silent.
Details: T-26 in `references/test_plan.md`.
**In the dashboard (2026-12-03):** `tools/dashboard.py --serial <port> --v8` reads it live over
generic OBD (`src/d2diag/obd/`, fields in `src/d2diag/signals/v8.json`): rpm, speed, coolant,
intake air, MAF, throttle, load, advance, both banks' trims, four O2 sensors, MIL, and
stored/pending P-codes. Read only, with no clear.
**Fault codes (2026-12-03):** Land Rover's full M5.2.1 P-code table (165 codes, MIL flag,
drive cycle) is in [`references/v8_dtc.md`](../../references/v8_dtc.md), in English and
Swedish. The dashboard shows the text. Same source: only NAS cars light the MIL for a fault,
so a European V8 can hold codes with the lamp dark.

- 🟡 **Fitment.** Discovery Series II 1999–2004 and Range Rover 38A 1999–2002, per Land Rover's
  own on-board diagnostics document for the M5.2.1, and Lynx's coverage list (which keeps it
  separate from the earlier GEMS). No other model uses it, so a Disco 2 V8 profile is also a
  late-P38 profile.
- 🟡 **Bus: K-line, documented.** Land Rover's *On-Board Diagnostics, Bosch M5.2.1 Engine
  Management* (revision December 2003, §2.2) lists exactly two bidirectional interfaces: the
  **diagnostics interface via K-line** and a **CAN link to the automatic gearbox (TCM)** only.
  So the engine ECU is on the same K-line as our Td5 work, and CAN is not on the OBD port. The
  same section says the TCM passes its OBD data and requests to the ECM, which stores the
  freeze frame and drives the MIL. That means gearbox emission codes are read **from the engine
  ECU**. Not yet seen on a car, hence 🟡.
- 🟡 **What the document gives us** (part 1, pages 1–33 of 98):
  - **Mode $06** is supported, with the TID/CID tables (TID $00 supported-TIDs bitmap, $01
    catalyst, $03 secondary air, $05 EVAP). `v8_probe` asks `06 00` as a cross-check.
  - **Fault maturing:** an emission fault is only logged and lights the MIL on the second
    drive cycle. Until then it is a *pending* code (Mode `07`, which `v8_probe` also reads).
    The MIL goes out after 3 fault-free warm-up cycles, and the code is erased after 40.
  - **Codes described so far:** P0420/P0430 (catalyst bank 1/2), P0300–P0308 (misfire),
    P1300 (catalyst-damaging misfire, flashing MIL), P1319 (misfire seen at < 15 % fuel level),
    P0170 (fuel trim).
  - **Links to SLABS** (Disco 2 only): the ECM takes **vehicle speed** and the **rough-road
    signal** from SLABS, and sends SLABS a multiplexed PWM signal for **HDC**. Misfire detection
    is suspended on rough road. This is why a SLABS fault gives the engine code P1590 (issue #2).
    It also sends the instrument pack a PWM coolant-temperature signal.
  - **Not in it:** the Land Rover-specific services, addresses or LIDs. It is an emissions
    document. Part 2 (pages 34–98: sensors, rough road §4.19, CAN §4.30) is not in the repo.
- 🟡 **Generic OBD-II.** The same Land Rover document covers it for OBD. Owners report reading
  engine codes with ELM327 + Torque, with mixed results ("cannot connect to ECU" for some).
  Which generic protocol it uses (ISO 9141-2 or ISO 14230) is not stated anywhere we found,
  including Land Rover's own OBD document.
  🟢 **Confirmed by a community report** (GitHub issue #2, D2 4.0 V8): a self-built WiFi ELM327
  tool read the engine code **P1590**, the generic "rough-road signal" fault that the ECU sets
  when SLABS reports an ABS problem. So generic OBD reaches the M5.2.1. The protocol the ELM327
  picked was not reported.
- 🔴 **Land Rover-specific channel** (what Testbook/Nanocom/Lynx/Faultmate use for live data
  and adaptations). There is no open source for the address, init, services or LID map. Other
  Bosch ECUs use 0x10/0x11/0x01 (VAG ME7), but that is not evidence for this ECU.
- 🔴 **BMW DS2.** BMW owned Rover when the M5.2.1 was developed, and BMW's own M5.2 (M62 V8)
  talks DS2. This is only an idea, but it is cheap to test.
- 🟡 **The rest of the car is shared.** SLABS, the airbag module (SRS) and the BCU are the same
  modules on the V8 and the Td5, so those parts of this project apply as they are. The gearbox
  (EAT) talks to the engine ECU over CAN; how it is diagnosed is a separate question.

**First step:** [`tools/v8_probe.py`](../../tools/v8_probe.py) (test T-26 in
`references/test_plan.md`). It tries a 5-baud init at 0x33, a functional fast init at 0x33,
physical fast inits at 0x10/0x11/0x12/0x01 and DS2. All of it is read only.

Sources:
- Land Rover Technical Academy, *Discovery Series II, Bosch M5.2.1*, 02-13-LR-W (1998):
  system description and the PCM DTC table.
- Land Rover, *On-Board Diagnostics — Bosch M5.2.1 Engine Management*, Discovery Series II
  1999–2004 MY / Range Rover 38A 1999–2002 MY, revision December 2003 (part 1, pp. 1–33).
- Blackbox Solutions, M5.2.1 product page: https://blackbox-solutions.com/shop/product/sm009
- Lynx coverage leaflet: https://rimmerbros.com/ItemFiles/Manuals/lynx_leaflet.pdf
- Faultmate MSV-2 on a 1999 P38 4.6 (Thor): https://stockholmviews.com/p38/faultmate-review.html
- Owner reports, Torque/ELM327 on a D2: https://landroverforums.com/forum/discovery-ii-18/torque-app-android-review-42985/page2
- ME7 fast-init addresses (not M5.2.1): https://github.com/NefMoto/NefMotoOpenSource/issues/123

## Why this is realistic

The bottom three layers of our stack — transport, K-line framing/init, KWP2000 — are
**vendor-neutral** (see [../discovery-2-td5/kline-protocol.md](../discovery-2-td5/kline-protocol.md)).
A new engine family is mostly a new **module profile**: address, init type, LID map,
optional seed→key, and fault tables. Thor/Bosch V8 (KWP2000 over K-line) is the
natural next target because it reuses the most, provided the probe confirms K-line/KWP2000.

## What's needed (each 🔴, help wanted)

- A Thor/GEMS/14CUX vehicle to sniff, or factory-tool traces.
- The `21 xx` (or memory-address) live-parameter map per system.
- Fault-code tables and clear routines.
- For 14CUX: the RAM layout (different paradigm — direct memory read, not services).

## Pointers

- `colinbourassa/libcomm14cux` — 14CUX serial protocol (petrol V8, raw memory read).
- `colinbourassa/memsgauge` / `librosco` — Rover MEMS (4-cyl K-series, ISO 9141-ish) —
  useful as a K-line/FTDI wiring and handshake reference, not V8-specific.
- Generic KWP2000/ISO 14230 libraries for the Thor init sequence.

> Have a Rover V8 and a K-line cable? The fastest way to start is a passive sniff of a
> factory tool session — open an issue and we'll help structure the capture.

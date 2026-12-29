# Webasto fuel-burning heater (FBH) — Thermo Top Z, W-Bus

## The unit (2026-12-02)
- **Webasto Thermo Top Z, diesel**, label "LR DISCO. AWR 7114" (photo, sister repo
  `05-inkorg.md`). Factory FBH (workshop manual 80-7/80-10).
- A **supplementary** heater, not a parking heater: it runs only with the engine running and
  below ~5 °C (an ambient switch closes its alternator feed). There is no cabin control.
- Connectors (manual): **C0925** pin 2 diagnostics, pin 3 alternator feed, pin 6 fuel pump;
  **C0926** pin 1 battery, pin 2 ground. The integrated circulation pump runs whenever the
  FBH is in standby or active.
- BCU setting "Fuel burning heater" exists; the reference tool showed it as UNKNOWN.

## Owner's manual (2026-12-02)
`references/notice-facile_Webasto_Thermo-Top-Z.pdf` (local copy, not committed: third-party
document) is the 4-page Swedish user leaflet for Thermo Top Z/E/C. It has **nothing on
diagnostics or W-Bus**. What it does say:
- The **Z is only a supplementary heater** for water-cooled engines. E and C are the parking
  versions (cabin, windscreen, engine), so the Z on this car can't preheat a parked car.
- Faults table (switches off automatically, "felindikering"):
  - no combustion after start and a repeat start, or the flame dies while running → switch
    off and on again, **no more than twice**, then a Webasto workshop;
  - doesn't switch on → no power: check its supply and ground points;
  - switches off while heating → overheated from low coolant: top up.
- Run it at least once a year for 10 minutes with a cold engine (the Z does that by itself
  below ~5 °C). Have it inspected every other year before the heating season. At least 20 %
  antifreeze. Never in a closed garage, and never at a filling station.
- After heavy smoke, unusual combustion noise or a fuel smell: switch off, pull the fuse,
  and leave it out of service until a Webasto-trained technician has checked it.

## Where it is on the diagnostic socket
**Not on the shared K-line.** Electrical Library 4.52 routes the ordinary modules (ECM, BCU,
SLABS, EAT, ACE, SRS) through header C0286 to OBD pin 7, and says separately: "The fuel burning
heater is connected to the diagnostic socket on a R wire." The 2000 circuit diagram has
**C0925-2 → C0040-13**, i.e. **OBD pin 13**, red 0.5 mm². Wire continuity not yet checked.
Consequences:
- It never collides with Td5/SLABS/BCU traffic, and they never collide with it.
- The node (pin 7 only) can't see it. A second transceiver on pin 13 would be needed
  (`hardware/aux-inputs.md`).
- A KKL cable reaches it through an OBD breakout: cable pin 7 → car pin 13 only.

## Protocol: Webasto W-Bus (kandidat until read on this car)
Source: the W-Bus notes shipped with libwbus and github.com/H4jen/webasto (`webasto_wbus.txt`,
2011, observational, Thermo Top V). Our frame builder reproduces every example frame in it,
checksums included (`tests/test_wbus_probe.py`).
- 2400 baud **8E1**, single wire (echo). Wake-up: 50 ms break, 50 ms idle.
- `F4 <len> <cmd> <data…> <xor>`: tester F → heater 4; len = bytes after it incl. checksum;
  XOR of everything before the checksum. Reply `4F <len> <cmd|0x80> <index> …`; NAK is `7F`.
- Read: `51 xx` identification (0A W-Bus version, 0B name, 0C capabilities, 01..09 IDs and
  dates), `50 xx` status/sensors (02 flags, 03 on/off bits, 05 temp/voltage/flame/power,
  06 hours and starts, 07 state), `53` static data, `56 01` error list, `56 02 <code>` detail.
- Acts or erases (never sent by our tools): `10` off, `20–25` on/vent/boost/pump, `44`
  keep-alive, `45` component test, `56 03` erase errors, `57 03` CO2 write; `38` unknown.

This is why the reference tool never read it: it only speaks KWP2000 at 10 400 baud on pin 7.
Webasto's own Thermo Test (W-Bus / "Thermo Top C/Z" setting) is the usual tool.

## On this car: KWP2000 at 0x51, not W-Bus (2026-12-03, belagt)

Measured and read through the K-line node with its L9637D moved to OBD pin 13 (`/fbh?probe=1`,
`/fbh?kwp=1..4` in `esp32/kline_node/wbus.h`):

- OBD pin 13 is wired (red wire in cavity 13) and sits at 12 V with ignition on, node unplugged.
- **W-Bus: total silence** in every variant: 2400/9600/10400, 8E1/8N1, 25/50/200 ms or no break,
  ignition off/on, engine running. The node's echo was clean every time.
- Passive listening (2400 8E1, 10400 8N1, 3 s each): nothing on the wire.
- **KWP2000 fast init + StartCommunication to address 0x51** (`81 51 F1 81 44`) answers
  `83 F1 51 C1 C2 46 8E`: positive, checksum OK, keybytes **C2 46** (non-standard: KB2 is not 8F).
  Addresses 33 (functional), 52, 58 and 10 are silent. StopCommunication `82` → `81 F1 51 C2 85`.
- **Every other request is refused with NRC 12** (subFunctionNotSupported-invalidFormat):
  `10 81`, `1A 80..9F`, `21 00..FF`, `18 02/00 FF 00`, `17 FF 00`, bare `1A`/`21`/`18`/`3E`.
  That holds with or without `10 81` first, and for tester addresses F1, F0 and 13 (the reply
  echoes whichever we used). Frames with a separate length byte, no address bytes or a
  functional header get no reply at all.

So the unit has a working KWP2000 link layer, but it rejects every standard read service in
the format we send. Open questions: a proprietary service set (Land Rover's Testbook/T4 FBH
procedures), a required session or security step, or a request layout this unit expects (e.g.
`3E 01`, `27 01` seed request). Not yet tried, and deliberately not swept blind: SIDs that act
(11 reset, 14 clear, 2E/3B write, 30 IO, 31 routines) stay excluded.

## Research leads (2026-12-03, web)

- **Webasto Thermo Test manual (v2.16), "OE-applications with K-Line":** "Landrover / Discovery,
  L25 / TT-Z / device selection **TT-Z BMW** / diagnosis via PIN 2 of the control unit". The
  same table gives TT-Z/C BMW for the L30 Range Rover and the MG Rover 75. The W-Bus table has
  only the L320 (TT-V). So Webasto itself files the D2 unit as a **K-line unit with BMW software**,
  not W-Bus. That fits the W-Bus silence on the car. Also from the manual: "At many OEM
  applications, the error memory can only be deleted via the OEM tester", and with the
  diagnostic cable connected a Thermo Top Z/C may not start from its normal trigger.
- **BMW's own SGBD for that heater generation**, `ZUHEIZ.prg` ("Zuheizer, Standheizung E38 E39
  E46 E53"): "Initialisierung und Kommunikationsparameter **DS2**". Jobs: IDENT, FS_LESEN,
  FS_LOESCHEN, STATUS_IO, BRENNDAUER_LESEN, STARTZAEHLER_LESEN, EEPROM/SPEICHER_LESEN, plus
  actuations (STEUERN_ZUHEIZER, STEUERN_KRAFTSTOFFPUMPE, …). Fault 0x0E "K-Bus Stoerung".
  The E60/E65 successors (`shzh60`, `SHZH_E65`) are KWP2000 (1A/18/3E/10). Source:
  emdzej.github.io/ediabasx-docs-sgbd. No baud or address is published there.
- **BMW DS2** (general, not heater-specific): 9600 baud 8E1, no init, frame
  `<addr> <len> <data…> <xor>` where len counts the whole frame; IDENT is command `00`. The
  BMW K-bus address of the auxiliary heater ("STH") is **0x6B** (wilhelm-docs, E38/E39/E46
  I/K-bus table, community source). DS2 diagnostic addresses often but not always match.
- **What answered at 0x51 is unexplained.** In BMW's K-bus table 0x51 is a mirror module, which
  this car doesn't have. Either the TT-Z BMW firmware also has a KWP2000 front end that accepts
  only 81/82 (our NRC 12 wall), or some other node is on pin 13. Not resolved.
- **Next test (read only):** DS2 at 9600 8E1, IDENT to 0x6B: `6B 04 00 6F`. If silent, sweep
  the DS2 IDENT (`<a> 04 00 <xor>`) over every address. IDENT reads only; FS_LESEN (`04`)
  afterwards. Never send DS2 0x05 (FS_LOESCHEN) or the STEUERN jobs.

## Car test 2026-12-03 (afternoon): DS2 and wider KWP sweeps, all negative

- **DS2** at 9600 (IDENT `<a> 04 00 <xor>`): 0x6B silent at 8E1 and 8N1, and a full sweep
  00..FF at 8E1 found nothing. So no DS2 on pin 13, at least not at 9600 with a plain IDENT.
- **KWP 0x51:** StartDiagnosticSession `10 xx` for every xx except 02/85 (programming) → 254×
  NRC 12. testerPresent `3E` from every tester address 00..FF → 256× NRC 12.
- So the unit at 0x51 accepts StartCommunication/StopCommunication and refuses everything
  else with NRC 12, regardless of service, parameter, session or tester address. The open
  question is what "TT-Z BMW" in Thermo Test actually sends. The way to settle it is to sniff
  Thermo Test (Windows, KKL cable, "TT-Z BMW") talking to the heater, with the node listening
  passively on pin 13.

## Tool
`tools/wbus_probe.py`, read only by construction (`_guard`). Test T-28 in `test_plan.md`.

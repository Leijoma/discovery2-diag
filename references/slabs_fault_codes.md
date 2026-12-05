# Discovery 2 SLABS (Wabco) — fault code list

Numbered fault types for the SLABS ECU (self-levelling + ABS). Source:
[rswsolutions.com — Discovery II ABS Codes](https://rswsolutions.com/category/discovery-ii-abs-codes/)
(paginated, retrieved 2026-08-07). The reference tool guide states "up to 47 different faults";
rsw lists more numbered entries (012–114) — probably including link-/engine-related ones.

> ⚠️ **These are the DISPLAY numbers (the tool's), not necessarily raw K-line indices.**
> Just as for Td5, we must cross-validate **raw fault byte/bit ↔ number ↔ text**
> by **sniffing the reference tool** while it reads SLABS fault codes (capture both the raw bytes
> and the displayed code at the same time). Only then can the `d2diag` SLABS decoder be built.

## Raw bit ↔ code anchors (2026-11-25)

| Bit (byte.bit) | Code | Text | Source |
|---|---|---|---|
| 3.4 | 020 (reference tool) | right front wheel speed sensor, output too low | sniff 2026-08-07, tool screen |
| 10.4 | 027 (reference tool) | shuttle valve switch, electrical failure | sniff 2026-08-07, tool screen |
| 5.4 | 064 (RSW) | front right sensor, electric fail | sensor unplugged, D2 V8, GitHub issue #3 |
| 5.5 | 065 (RSW) | rear left sensor, electric fail | same; RL unplugged alone 2026-11-26 → 5.5 current, `21 50`@1 = 00 |
| 5.6 | 066 (RSW) | front left sensor, electric fail | same |
| 5.7 | 067 (RSW) | rear right sensor, electric fail | same |
| 14.0 | ? | unknown, logged on a second car | tester's D2 V8, 2026-12-03 (with 027 logged, nothing current) |
| 14.3 | ? | unknown, logged on a second car | same read |

**Two numbering schemes.** The reference tool shows the FR "output too low" fault as **020**,
while RSW lists it as **044**, and RSW's own 020 is "No Batt Supply Voltage". So RSW's numbers
are not the tool's. Bits 5.4–5.7 carry RSW numbers because that is how they were found. The
sensor index in the bits is FR, RL, FL, RR, the same as RSW's sensor rows and `21 50`.
Byte 3 bits 5–7 are therefore good candidates for "output too low" RL, FL and RR. That is a
guess from the pattern and has not been tested.

## Systematic structure (important clue)
The codes are regular → the raw indices likely map systematically. Per **8 valves**
(4 wheels × in/out) and per **fault type** there is a code:
open circuit → short to gnd → short to supply → **drive** short to supply.
Same for the **4 wheel-speed sensors** (electric fail / output low / bad output),
**pump relay**, **brake-light relay** and **pump** (monitor/sticking/running).

## Full lista

| Code | Description |
|---|---|
| 012 | Pump Fail — Monitor Line |
| 013 | Pump Fail — Pump Not Running When On |
| 014 | Pump Fail — Pump Sticking |
| 015 | Pump Fail — Pump Running When Not On |
| 016 | Shuttle Valve Switch Long Term Failure |
| 017 | ECU Internal Valve Relay Bad |
| 020 | No Batt Supply Voltage |
| 021 | Engine PWM Signal Bad |
| 022 | ECU Gnd or Reference Gnd Bad |
| 023 | Gear Info Not Valid |
| 030 | Front Right In Valve — Open Circuit |
| 031 | Front Right Out Valve — Open Circuit |
| 032 | Front Left In Valve — Open Circuit |
| 033 | Front Left Out Valve — Open Circuit |
| 034 | Rear Right In Valve — Open Circuit |
| 035 | Rear Right Out Valve — Open Circuit |
| 036 | Rear Left In Valve — Open Circuit |
| 037 | Rear Left Out Valve — Open Circuit |
| 040 | Pump Relay — Open Circuit |
| 041 | Brake Light Relay — Open Circuit |
| 044 | Front Right Sensor — Output Low |
| 045 | Rear Left Sensor — Output Low |
| 046 | Front Left Sensor — Output Low |
| 047 | Rear Right Sensor — Output Low |
| 050 | Front Right In Valve — Short To Gnd |
| 051 | Front Right Out Valve — Short To Gnd |
| 052 | Front Left In Valve — Short To Gnd |
| 053 | Front Left Out Valve — Short To Gnd |
| 054 | Rear Right In Valve — Short To Gnd |
| 055 | Rear Right Out Valve — Short To Gnd |
| 056 | Rear Left In Valve — Short To Gnd |
| 057 | Rear Left Out Valve — Short To Gnd |
| 060 | Pump Relay — Short To Gnd |
| 061 | Brake Light Relay — Short To Gnd |
| 064 | Front Right Sensor — Electric Fail |
| 065 | Rear Left Sensor — Electric Fail |
| 066 | Front Left Sensor — Electric Fail |
| 067 | Rear Right Sensor — Electric Fail |
| 070 | Front Right In Valve — Short to Supply |
| 071 | Front Right Out Valve — Short to Supply |
| 072 | Front Left In Valve — Short to Supply |
| 073 | Front Left Out Valve — Short to Supply |
| 074 | Rear Right In Valve — Short to Supply |
| 075 | Rear Right Out Valve — Short to Supply |
| 076 | Rear Left In Valve — Short to Supply |
| 077 | Rear Left Out Valve — Short to Supply |
| 080 | Pump Relay — Short To Supply |
| 081 | Brake Light Relay — Short to Supply |
| ~082–089 | Sensor — Bad Output (Front Right / Rear Left / Front Left / Rear Right) *(exact numbers not captured — verify)* |
| 090 | Front Right In Valve — Drive Short to Supply |
| 091 | Front Right Out Valve — Drive Short to Supply |
| 092 | Front Left In Valve — Drive Short to Supply |
| 093 | Front Left Out Valve — Drive Short to Supply |
| 094 | Rear Right In Valve — Drive Short to Supply |
| 095 | Rear Right Out Valve — Drive Short to Supply |
| 096 | Rear Left In Valve — Drive Short to Supply |
| 097 | Rear Left Out Valve — Drive Short to Supply |
| 100 | Pump Relay — Drive Short to Supply |
| 101 | Brake Light Relay — Drive Short to Supply |
| 110 | Sticking Throttle Detected |
| 111 | Shuttle Valve Sticking |
| 112 | Internal ECU comms error |
| 113 | Shuttle Valve Switch Dynamic Failure |
| 114 | Shuttle Valve Switch Electrical Failure |

## Three-amigos link
The "three amigos" (ABS + TC + HDC lamps) light up for many of these — especially
**wheel-speed sensor faults** (044–047 low, 064–067 electric fail, ~082–089 bad
output) and the **shuttle valve** (016, 111, 113, 114). During the sniff: read SLABS fault codes
and note which are **Current** vs **Intermittent** + counter → cross against this list.

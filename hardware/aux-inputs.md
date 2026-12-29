# Car inputs on the K-line node

The node also reads the car's own inputs and passes them to the Pi over the USB uplink. These
are the reverse light and three more on/off inputs, the steering-wheel buttons, and 12 V
measuring channels for hunting intermittent faults. The firmware is in
[`esp32/kline_node/aux_io.h`](../esp32/kline_node/aux_io.h). The node is powered by the Pi, so
it is up whenever the Pi is, and it is up first.

> ⚠️ Never connect a loom wire straight to an ESP32 pin. Every input below has a divider, a
> capacitor and a clamp, or an optocoupler, in between.

The inputs are **off by default** (`/aux?on=1` turns them on, and the setting is persisted),
because unwired ADC pins float and would produce random presses.

## Pins

| Input | ESP32 pin | Front end |
|---|---|---|
| Reverse light (camera trigger wire) | GPIO25 | opto board IN1 (`rev`) |
| din2–din4 (on/off) | GPIO26, 27, 14 | opto board IN2–IN4 |
| aux1–aux5 (12 V, ESP32 ADC) | GPIO36, 39, 32, 33, 35 | 12 V divider |
| ADS1115 A0–A3 (12 V, precise) | I²C SDA GPIO21, SCL GPIO22 | 12 V divider on each input |
| Steering-wheel ladder (C0098 pin 2/3, SB/SR) | GPIO34 | 2.2 kΩ pull-up to 3.3 V |
| (taken) K-line | GPIO16/17 | L9637D |

The ESP32's own analogue inputs are on ADC1 only, because ADC2 doesn't work while WiFi is on.
GPIO 0, 2, 5, 12 and 15 are boot-strapping pins and are avoided.

## 12 V measuring channel (aux1–5 and ADS A0–A3)

```
probe ─ 100 kΩ ─┬───────────── GPIO (ADC1) or ADS1115 Ax
                ├─ 15 kΩ ─ GND
                ├─ 100 nF ─ GND
                └─ BAT54S: to 3.3 V and GND (clamp)
```
- 16 V gives 2.09 V at the pin, inside the ESP32 ADC's linear range at 11 dB (about
  0.15–2.45 V) and inside the ADS1115's ±4.096 V range.
- 100 kΩ in series means a shorted probe draws ~0.15 mA, so the probe can touch anything.
- 100 nF over ~13 kΩ is a ~1.3 ms filter. That removes spikes but keeps a 200 ms drop.

| Channel | Resolution at 12 V | Sampled | Use |
|---|---|---|---|
| `aux1`–`aux5` (ESP32 ADC) | ~30 mV, ±50–100 mV noise | every 5 ms | a feed that drops out |
| `ads0`–`ads3` (ADS1115, single-ended) | ~1 mV | every 30 ms | an exact voltage |
| `ads01`, `ads23` (ADS1115, A0−A1 and A2−A3) | ~0.06 mV, ±1.96 V range | every 30 ms | the voltage **between** two probes: an earth offset, or the drop over a connector |

For an earth fault, put A0 on one side of the earth (e.g. the engine block) and A1 on the other
(battery minus), and watch `ads01` while something heavy runs. More than ~0.2 V is a bad earth.
The ADS1115 module runs on 3.3 V (VDD → the node's 3.3 V), with ADDR to GND (address 0x48).
Without the board, its channels are simply missing.

Each channel is logged as **mean, min and max per second** (`aux` in Influx), for the channels
switched on in `/aux?mask=` (bit 0 = aux1 … bit 4 = aux5, bit 5–8 = ads0–ads3, bit 9 = ads01,
bit 10 = ads23). A drop shows as a low `_min` in that second.

## Real-time clock (DS3231)

A DS3231 module on the same I²C bus as the ADS1115: VCC → 3.3 V, GND, SDA → GPIO21,
SCL → GPIO22. Its address is 0x68, so it doesn't clash with the ADS1115 at 0x48. Most modules
have their own pull-ups, like the ADS1115 module. Two sets in parallel are fine at this bus
length. Fit the coin cell: without it the clock is lost at every ignition-off, and the node
ignores it (oscillator-stop flag). Some cheap modules have a charging circuit meant for an
LR2032. With a plain CR2032, remove the diode or resistor that feeds it (search "DS3231 module
charging diode"). The firmware finds the module by itself.

## Steering-wheel buttons

The original radio is gone, so the node feeds the ladder itself:
```
3.3 V ─ 2.2 kΩ ─┬─ 1 kΩ ─┬─ GPIO34
                │        ├─ 100 nF ─ GND
                │        └─ BAT54S clamp
                └─ SB (C0098 pin 2) ── ladder in the wheel ── SR (C0098 pin 3) ─ GND
```
Forum values, **not yet measured on this car**:

| Button | Ω | Expected at the pin |
|---|---|---|
| vol_down | 0 | 0 V |
| vol_up | 390 | 0.50 V |
| seek_up | 860 | 0.93 V |
| seek_down | 1680 | 1.43 V |
| mode | 2680 | 1.81 V |
| none | open | 3.3 V |

**Before connecting:** check with a meter that nothing feeds SB/SR (no voltage to earth with
the ignition on), then measure each button's resistance across SB–SR. If the values differ, edit
`SWC_BTN` in `aux_io.h`. `/data` shows the live level as `aux.swc_mv`, and an unknown level
shows up as `?<mV>`.

## On/off inputs (PC817 opto board)

A 4-channel PC817 board (for example HY-M154, "3.6–30 V"). On the input side: 12 V signal to
`INx`, car earth to `G`. **IN1 is the reverse light.** On the output side: `VCC` to **the node's
3.3 V** (not 5 V), `GND` to the node's GND, and the outputs to GPIO25/26/27/14. The firmware
expects an output to go **low when its input is live** (`DIN_ACTIVE_LOW`). Check the board's
jumper and flip that constant if it is the other way. The board is rated for 30 V, which is not
the ~40 V of a load dump. For a permanent install, put a 24 V TVS across each input in use.

## What goes out

Over USB to the Pi, immediately on each edge (a level refresh every 5 s):
```
@I rev 1            reverse engaged (0 = off); also din2..din4
@K vol_up 1         button pressed (0 = released); ?1234 = a level not in the table
```
To Influx (via the Pi relay, WiFi or the flash spill):
```
aux,vehicle=… aux1=12.31,aux1_min=12.10,aux1_max=12.40,ads01=0.0412,…   1 Hz, /aux?mask=
input,vehicle=…,name=rev state=1i                       edges
swc,vehicle=…,btn=vol_up state=1i,mv=497i               edges
```
Controls: `/aux?on=1|0`, `/aux?mask=0x7FF` (all channels). `/data` → `aux`.

## Later: a second K-line for the Webasto heater (OBD pin 13)

The fuel-burning heater has its own diagnostic wire to OBD pin 13 and speaks W-Bus at
2400 8E1 (`references/webasto_fbh.md`). To log it, put a second L9637D on the lab board with
its K pin on OBD 13, and drive it from the ESP32's free UART1 (e.g. RX GPIO4, TX GPIO13).
UART0 is USB, and UART2 (GPIO16/17) is the main K-line. It can run alongside the Td5 session
because it is a separate wire. Not built yet: first see if the heater answers (T-28).

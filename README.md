# Discovery 2 (Td5 & V8) — Open Diagnostic Platform

An open, modular diagnostics platform for the Land Rover Discovery 2, **Td5 and
V8**. The D2 is a little too old for CAN bus, so it talks to its control modules over
**K-line**. With a cheap OBD2-to-USB cable (~€20–30) this project speaks that
protocol from your own computer — no proprietary tool required.

The goal isn't just another fault-code reader: it's a **library** where the Td5
was the first implementation and the V8 the second, but the layered architecture is meant to extend to
other modules, vehicles and protocols. There's also a mobile-friendly web
dashboard on top so it's usable in the driveway from a phone.

> ⚠️ **Hobby / research project.** Reverse-engineered from bus traffic and
> community documentation. It reads a lot reliably, but it is not a finished
> product like a commercial tool. Use at your own risk; see the safety notes.

## 📚 Knowledge base

The reverse-engineering itself — every module, signal, and service, tagged
**🟢 proven / 🟡 assumed / 🔴 unknown** with its evidence — lives in **[`docs/`](docs/README.md)**.
It's written to be a public reference the community can compile and correct, and to
extend to the Rover V8 platforms over time. Start at
[docs/discovery-2-td5/](docs/discovery-2-td5/README.md).

## What it can do today

- **Read & clear fault codes** — TD5 and SLABS (ABS + self-levelling air
  suspension) are proven against the car; SRS/airbag is **experimental** and
  strictly read-only.
- **V8 engine (Bosch Motronic M5.2.1)** — live data and stored/pending fault codes
  over generic OBD-II (ISO 9141-2, the only protocol the M5.2.1 answers), with Land
  Rover's M5.2.1 fault-code table in English and Swedish. Read-only by construction:
  it can never clear codes. Tested on two D2 V8s.
- **Chassis and body modules are shared**: SLABS, airbag and BCU are the same on the
  Td5 and the V8, so those tools work on both (SLABS is proven on a V8 too).
- **Defender Td5 (untested, likely to work):** the engine ECU is the same Td5 unit as
  the D2's, and a Defender's Wabco ABS has been read at 0x29 with the same services as
  the D2's SLABS ([issue #6](https://github.com/Leijoma/discovery2-diag/issues/6)). This
  tool hasn't run on a Defender yet. If you have one, test T-29 in
  [`references/test_plan.md`](references/test_plan.md) is a 5-minute read-only check,
  and a [car reading issue](https://github.com/Leijoma/discovery2-diag/issues/new/choose)
  with the result would settle it.
- **Live engine data** from the TD5 ECU — rpm, coolant/air/fuel temperatures,
  manifold (boost) pressure, **mass air flow (MAF)**, battery, accelerator tracks,
  cylinder injector balance, immobiliser status, …
- **SLABS actuator tests** — ABS pump, per-wheel valve tests and the **ABS
  bleed procedure**, ride-height raise/lower, compressor, exhaust valve, buzzer.
- **BCU** — connect (5-baud slow init) and read immobiliser status. The EKA
  (emergency key access) code turned out to be **gated behind SecurityAccess**
  (Valeo seed→key unknown), so it can't be read — see the [BCU knowledge-base page](docs/discovery-2-td5/bcu.md).
- **Mobile-first web dashboard** — a single vanilla-JS app (Connect · Faults ·
  Inputs · Outputs · Utilities), mock ↔ live switchable at runtime, with a
  one-click fault scan across every module. A password-gated **`/admin` mapping
  console** (coverage map, labelled capture) is the *same app* with the
  reverse-engineering tabs revealed.
- **Reverse-engineering tools** — a passive sniff decoder, an active
  differential-mapping harness, full **raw TX/RX logging** of every live session,
  and an offline analyser (`tools/raw_analyze.py`) that surfaces every *unmapped*
  byte and correlates it against rpm — this is how the MAF field was found. A
  declarative signal store turns confirmed mappings into permanent, machine-readable
  knowledge, and feeds the [knowledge base](docs/README.md).

ACE, the automatic gearbox (EAT) and BCU fault lists are partially
reverse-engineered but not yet decoded in code.

## Hardware

- A generic **OBD2-to-USB K-line cable** (KKL 409.1 style, FTDI FT232 / CH340 /
  CP210x). ~€20–30 on the usual sites. That's it.
- Optional, for **passive sniffing** of another tool's traffic: an ESP32 + an
  L9637D K-line front-end (RX-only), or an OBD splitter with pin 7 passed through.

## Architecture

A strict, bottom-up layer stack — each layer is decoupled and unit-tested:

```
Web dashboard   (stdlib HTTP + SSE, vanilla JS, mobile-first, zero deps)
Module layer    (Td5 · Slabs · Airbag — establish / read faults / live data / actuators)
OBD             (generic OBD-II over ISO 9141-2, 5-baud init — the V8 engine's path)
KWP2000         (10/27/3E/21/30/31 · negative responses · responsePending · addressed mode)
K-Line          (framing addressed+unaddressed, checksum, fast + 5-baud slow init, retries)
Transport       (raw bytes in/out — no protocol knowledge; pyserial)
```

Supporting pieces: a **signal store** (`src/d2diag/signals/*.json`) read and
written by both the decoders and the auto-mapper, a passive **sniff** subsystem,
and the `web` dashboard. Nothing above the transport layer knows *how* the bytes
travel:

```python
from d2diag.transport import SerialTransport
from d2diag.kwp2000 import KWP2000
from d2diag.kline import KLine
from d2diag.td5 import Td5

td5 = Td5(KWP2000(KLine(SerialTransport("/dev/cu.usbserial-XXXX")), tolerant=True))
with td5:
    td5.establish()             # fast init → session → SecurityAccess unlock
    print(td5.read_faults())
    print(td5.read_all())       # decoded live data
```

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

Tests run without hardware against a simulated half-duplex ECU (pyserial's
`loop://`), so you can hack on it with no car attached.

Run the dashboard:

```bash
# Try it with no car (mock data):
PYTHONPATH=src python3 tools/dashboard.py --mock

# Against the real vehicle (ignition on, stationary):
PYTHONPATH=src python3 tools/dashboard.py --serial /dev/cu.usbserial-XXXX

# D2 V8 engine (generic OBD; add --mock instead of --serial to try it without a car):
PYTHONPATH=src python3 tools/dashboard.py --serial /dev/cu.usbserial-XXXX --v8
```

Then open <http://localhost:8080> — from the same machine, or from your phone on
the same network. You can switch mock ↔ live from the header. The machine with
the cable runs the server; the phone is just a browser (it never touches the
cable).

### Running on a Raspberry Pi (in the car)

The natural home is a **Raspberry Pi** wired to the OBD port — power it, connect
your phone, open the dashboard. Runs on the system Python (`PYTHONPATH=src` +
`python3-serial`, no venv needed); autostart it with a `systemd` service and reach
it at `http://<pi>.local:8080`. `--serial auto` finds the KKL cable and keeps
retrying until it's plugged in, so the UI is always up. Add `--raw-log` to capture
all bus traffic for later mapping, and `--admin-password` to protect `/admin`.

Read-only sanity check against a module:

```bash
PYTHONPATH=src python3 tools/verify_ecu.py td5   /dev/cu.usbserial-XXXX
PYTHONPATH=src python3 tools/verify_ecu.py slabs /dev/cu.usbserial-XXXX
```

### Serial port on macOS

`resolve_serial_port("auto")` finds the cable automatically
(`/dev/cu.usbserial-*`, `/dev/cu.wchusbserial*`, `/dev/cu.SLAB_USBtoUART*`), or
pass the port explicitly.

- Use **`/dev/cu.*`**, never `/dev/tty.*` — `tty` blocks waiting for carrier
  (DCD); `cu` (call-out) is correct for a KKL cable.
- **Drivers:** FTDI and CH34x are built into modern macOS. CH340 clones may need
  the WCH VCP driver; CP210x may need the Silicon Labs VCP.
- No `dialout` group / root needed for `/dev/cu.*` on macOS.
- FTDI's default 16 ms latency timer can jitter K-line fast init, but the
  tolerant `converse()`/`establish()` retry compensates — keep `tolerant=True`.

### Serial port on Linux / Raspberry Pi

- Ports are `/dev/ttyUSB*` (or the stable `/dev/serial/by-id/*`, which
  `resolve_serial_port("auto")` prefers). The user must be in the **`dialout`** group.
- **FTDI fast-init gotcha:** the fast-init low pulse uses a ~360-baud trick that
  FTDI on Linux can't set — it clamps to a much higher rate, giving a ~2 ms pulse
  instead of 25 ms, and the ECU never wakes. The transport detects Linux and uses an
  OS-timed `send_break` instead (proven in the car, 2026-08-21). Also set the FTDI
  **latency timer to 1 ms** (`/sys/bus/usb-serial/devices/ttyUSB0/latency_timer`, or
  a udev rule) for snappy K-line timing.

### Serial port on Windows

- Pass the port explicitly (`--serial COM4`) — auto-detection covers macOS/Linux only. Find it
  in Device Manager → Ports (COM & LPT). Only one program can hold a COM port at a time.
- **Fast-init gotcha:** `flush()` returns before the pulse byte has left the FTDI, so the
  transport waits out the byte before restoring the baud rate (proven in the car with an
  FT232R, 2026-11-23). Td5 and SLABS verified.
- If port 8080 is taken (`WinError 10013`), use `--port 8090`.

## Safety

K-line is a shared bus and this tool can *write* to ECUs. The design is
read-first and conservative:

- Fault reads and live data are read-only.
- Actuator tests (ABS pump, valves, air suspension) run only when you press the
  button, always behind a confirmation, and should be done **stationary with the
  ignition on**.
- **The airbag/SRS module is read-only by construction** — no clear, no outputs,
  no security writes. Never actuate pyrotechnic circuits.
- BCU output writes and the active mapping harness are gated / read-only by
  default.

## Status

- [x] Transport, K-Line (addressed + unaddressed framing, fast + slow init), KWP2000
- [x] Td5 — SecurityAccess seed→key, session, ~20 live signals incl. **MAF** and
      immobiliser status, faults, output + injector tests (validated on the car)
- [x] SLABS — faults, live data, actuator tests + ABS bleed. Connects on the first
      attempt since the fast-init pulse was corrected (2026-08-19): our TiniH was
      ~32 ms instead of the 25 ms ISO 14230-2 specifies, because the UART stop bit
      after the wake byte was unaccounted for and `time.sleep` overshoots. The Td5
      (Lucas) tolerated it for months; the Wabco module did not.
- [x] V8 engine (Bosch M5.2.1) — generic OBD live data + stored/pending codes with
      the Land Rover code table (EN/SV), read-only; proven on two D2 V8s. No Land
      Rover-specific channel found yet (KWP2000 fast init is silent).
- [~] Airbag/SRS — read-only fault read (experimental, addressed framing at 0x5B)
- [~] ACE / auto gearbox (EAT) / BCU — partially reverse-engineered
- [x] Web dashboard (mobile v2 + `/admin` mapping console), signal store, sniff
      decoder, active differential mapping, raw-log analyser
- [x] Raspberry-Pi deployment (systemd autostart) + Linux fast-init fix (`send_break`)
- [x] Public **[knowledge base](docs/README.md)** — confidence-tagged protocol reference

380 unit tests, all passing, run without hardware.

## Contributing

If you're equally nerdy — building something similar, have useful documentation,
or want to help develop and test — contributions of **data, mappings, docs or
code** are very welcome. Verifying every mapping (warning lights, sensor values,
status bits) against the car is slow, so extra hands and extra cars help a lot.
You don't need to write code: a reading from your car, pasted into a **Car reading** issue, is
one of the most useful things you can send. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits & references

This project stands on other people's work. Full licenses and exactly what was
used are in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

- **seed→key** (immobiliser SecurityAccess): ported from
  [pajacobson/td5keygen](https://github.com/pajacobson/td5keygen) (BSD-2-Clause).
- **protocol reference** (framing, ECU addresses, init/session, identifiers,
  fault-code map): [EA2EGA/Ekaitza_Itzali](https://github.com/EA2EGA/Ekaitza_Itzali)
  — protocol facts only, no code copied. Credits there to OffTrack (ECU
  disassembly) and Luca72 (Arduino reference).
- **K-line front-end** (fast-init timing, burst reads, L9637D):
  [muki01/OBD2_K-line_Reader](https://github.com/muki01/OBD2_K-line_Reader) (MIT snapshot; upstream GPL-3.0 since 2026-10-02).
- **UI theme tokens**: [facebook/astryx](https://astryx.atmeta.com/) neutral theme
  (Meta's open-source design system, MIT) — colour/spacing values only.
- **Td5 fault-code text**: cross-validated against a public, community-maintained
  Td5 fault-code list (offset/bit → fault text only).
- Thanks to the **Land Rover community** (forums and shared notes) for fault
  codes, menu structures and protocol tips that made the reverse engineering
  possible.

- **Contributors and test cars**: Jake Hopkins (Windows support, PR #4), kiwi6068 (SLABS wheel
  order and the second D2 V8, issue #3), the V8 tester behind T-26, and James Wright, whose
  MIT-era work on a second D2 Td5 in
  [openostler/ostler-pack-lr-d2](https://github.com/openostler/ostler-pack-lr-d2) (before its
  2026-10-06 relicense) gave the tolerant-reply checksum fix and the `21 1E` / `21 36` / `21 42`
  / `21 48` / `21 1C` mappings.

Contributing data or code? Add yourself here.

## License

The aim is that what people learn about these cars stays shared and can always flow back here.

- **Code: [AGPL-3.0-or-later](LICENSE).** Use it freely, commercially too. If you distribute a
  modified version, or run one as a service for others (the dashboard is a web server), you
  share its source under the same license.
- **Data and documentation: [CC BY-SA 4.0](LICENSE-DATA).** That is the signal store
  (`src/d2diag/signals/*.json`), the fault-code tables (`src/d2diag/obd/v8_dtc.json`),
  [`docs/`](docs/README.md) and [`references/`](references/), except third-party material marked
  as such. Copies credit this project, and adapted versions are shared alike.
- **Versions up to commit `701a08e` (2026-12-05) were MIT**, and copies obtained under those terms
  keep them. MIT contributions and third-party components keep their own notices; see
  [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Facts about a car (which bit is the reverse switch) aren't owned by anyone. If you find one,
please bring it here: open an issue, even with just a raw reading. It will be credited where
it lands. See [CONTRIBUTING.md](CONTRIBUTING.md).

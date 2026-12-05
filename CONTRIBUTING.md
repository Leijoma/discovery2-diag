# Contributing

This repo tries to be the place where what is known about diagnosing the Discovery 2 is
collected, checked and kept. Every car is a little different, so the most useful
contribution is often not code but **a reading from your car**.

## Without writing code

1. Pick a test from [`references/test_plan.md`](references/test_plan.md), or just run the
   read-only check for your engine:
   `PYTHONPATH=src python3 tools/verify_ecu.py td5 auto` (Td5) or
   `PYTHONPATH=src python3 tools/v8_probe.py auto` (V8).
2. Open an issue with the **Car reading** template and paste the output. Say what the car is
   (year, engine, gearbox, left/right-hand drive). A raw dump with no interpretation is fine.
   Working out what it means is our job.
3. **Remove your VIN** before posting. Some tools print it.

Each test in the plan has a decision rule written before the test, so a reading can't be
bent to fit afterwards. Results that don't settle anything are recorded too.

## Safety

Read-only unless a test says otherwise. Stationary, ignition on. The airbag module is never
written to. No BCU session with the engine running, because it can blank the instrument cluster.
Actuator tests always ask first.

## Code and data

- Tests run without hardware: `pip install -e ".[dev]" && pytest -q`.
- Field mappings live in `src/d2diag/signals/*.json` and nowhere else. Each one is `belagt`
  (verified on a car, with the source saying which car and how) or `kandidat`. Don't promote a
  candidate on plausibility.
- Comments say *why*, and name the capture or test a protocol fact came from.
- English everywhere.

## Licensing

Contributions are accepted under the project's licenses: code under AGPL-3.0-or-later, data and
documentation under CC BY-SA 4.0 (see the README). There is no CLA. You keep your copyright, and
nobody, the maintainer included, can take the project closed.

## Credit

Findings are credited where they land: in the signal store's `source`, in the commit (as author
when the code is yours) and in the README.

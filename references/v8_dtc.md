# V8 (Bosch M5.2.1) fault codes

The engine ECU's P-codes for the Discovery Series II V8 (and the Range Rover 38A 1999–2002,
same ECU). **`belagt`** rows are Land Rover's own table: *Discovery Series II, Bosch M5.2.1*,
Technical Academy 02-13-LR-W (1998), "PCM diagnostic trouble codes". **`kandidat`** rows and the
detail variants come from a community list (landroverforums.com, "Land Rover Discovery 2 P code
list complete with transmission fault codes", thread 52504). Its own thread warns that lists
differ, so check against RAVE where it matters. The English text is the sources' wording. The
Swedish is our translation. **MIL** = whether the code raises a MIL event. **Cycle** = the
drive-cycle group (A–D) needed before the ECM re-validates the fault.

What the same document says about the codes:
- A code stays in memory for **40 trips**. An emission fault must occur on **two consecutive
  drive cycles** before it raises a MIL event ("debouncing"). Catalyst-damaging misfire (P1300)
  flashes the MIL at once.
- **Only NAS (North American) cars light the MIL for a fault.** Other markets store the MIL event
  but keep the lamp off, apart from the bulb check at ignition on. A European V8 can therefore
  hold codes with the lamp dark: read them (`03`/`07`), don't trust the lamp.
- Freeze frame (OBD mode 02) is stored for the highest-priority fault: rpm, load, P-code, short
  and long trims A/B, fuelling status, coolant and road speed.

The dashboard's V8 module reads codes over generic OBD (`03` stored, `07` pending) and shows the
English text. This file is generated from `src/d2diag/obd/v8_dtc.json`:
`PYTHONPATH=src python3 -m d2diag.obd.dtc`.

| Code | Conf. | MIL | Cycle | English | Svenska |
|---|---|---|---|---|---|
| P0100 | belagt | Y | A | Mass or Volume Air Flow Circuit Malfunction | Luftmassemätare (MAF), krets, fel |
| P0101 | belagt | Y | B | Mass or Volume Air Flow Circuit Range/Performance Problem | Luftmassemätare (MAF), krets, utanför område/funktion |
| P0102 | belagt | Y | A | Mass or Volume Air Flow Circuit Low Input | Luftmassemätare (MAF), krets, låg signal |
| P0103 | belagt | Y | A | Mass or Volume Air Flow Circuit High Input | Luftmassemätare (MAF), krets, hög signal |
| P0111 | belagt | Y | B | Intake Air Temperature Circuit Range/Performance Problem | Insugsluftens temperaturgivare, krets, utanför område/funktion |
| P0112 | belagt | Y | B | Intake Air Temperature Circuit Low Input | Insugsluftens temperaturgivare, krets, låg signal |
| P0113 | belagt | Y | B | Intake Air Temperature Circuit High Input | Insugsluftens temperaturgivare, krets, hög signal |
| P0115 | belagt | Y | D | Engine Coolant Temperature Circuit Malfunction | Kylvätskans temperaturgivare, krets, fel |
| P0116 | belagt | Y | D | Engine Coolant Temperature Circuit Range/Performance Problem | Kylvätskans temperaturgivare, krets, utanför område/funktion |
| P0117 | belagt | Y | D | Engine Coolant Temperature Circuit Low Input | Kylvätskans temperaturgivare, krets, låg signal |
| P0118 | belagt | Y | D | Engine Coolant Temperature Circuit High Input | Kylvätskans temperaturgivare, krets, hög signal |
| P0120 | belagt | Y | B | Throttle/Pedal Position Sensor/Switch A Circuit Malfunction | Gasspjällägesgivare A, krets, fel |
| P0122 | belagt | Y | B | Throttle/Pedal Position Sensor/Switch A Circuit Low Input | Gasspjällägesgivare A, krets, låg signal |
| P0123 | belagt | Y | B | Throttle/Pedal Position Sensor/Switch A Circuit High Input | Gasspjällägesgivare A, krets, hög signal |
| P0130 | belagt | Y | C | O2 Sensor Circuit Malfunction (Bank 1 Sensor 1) | Lambdasond bank 1 givare 1: krets, fel |
| P0131 | belagt | Y | C | O2 Sensor Circuit Low Voltage (Bank 1 Sensor 1) | Lambdasond bank 1 givare 1: låg spänning |
| P0132 | belagt | Y | C | O2 Sensor Circuit High Voltage (Bank 1 Sensor 1) | Lambdasond bank 1 givare 1: hög spänning |
| P0133 | belagt | Y | C | O2 Sensor Circuit Slow Response (Bank 1 Sensor 1) | Lambdasond bank 1 givare 1: långsam respons |
| P0134 | belagt | Y | C | O2 Sensor Circuit No Activity Detected (Bank 1 Sensor 1) | Lambdasond bank 1 givare 1: ingen aktivitet |
| P0135 | belagt | Y | C | O2 Sensor Heater Circuit Malfunction (Bank 1 Sensor 1) | Lambdasond bank 1 givare 1: värmarkrets, fel |
| P0136 | belagt | Y | C | O2 Sensor Circuit Malfunction (Bank 1 Sensor 2) | Lambdasond bank 1 givare 2: krets, fel |
| P0137 | belagt | Y | C | O2 Sensor Circuit Low Voltage (Bank 1 Sensor 2) | Lambdasond bank 1 givare 2: låg spänning |
| P0138 | belagt | Y | C | O2 Sensor Circuit High Voltage (Bank 1 Sensor 2) | Lambdasond bank 1 givare 2: hög spänning |
| P0139 | kandidat | ? | C | Lambda sensor aging downstream bank 1 | Lambdasond efter katalysatorn åldrad, bank 1 |
| P0140 | belagt | Y | C | O2 Sensor Circuit No Activity Detected (Bank 1 Sensor 2) | Lambdasond bank 1 givare 2: ingen aktivitet |
| P0141 | belagt | Y | C | O2 Sensor Heater Circuit Malfunction (Bank 1 Sensor 2) | Lambdasond bank 1 givare 2: värmarkrets, fel |
| P0150 | belagt | Y | C | O2 Sensor Circuit Malfunction (Bank 2 Sensor 1) | Lambdasond bank 2 givare 1: krets, fel |
| P0151 | belagt | Y | C | O2 Sensor Circuit Low Voltage (Bank 2 Sensor 1) | Lambdasond bank 2 givare 1: låg spänning |
| P0152 | belagt | Y | C | O2 Sensor Circuit High Voltage (Bank 2 Sensor 1) | Lambdasond bank 2 givare 1: hög spänning |
| P0153 | belagt | Y | C | O2 Sensor Circuit Slow Response (Bank 2 Sensor 1) | Lambdasond bank 2 givare 1: långsam respons |
| P0154 | belagt | Y | C | O2 Sensor Circuit No Activity Detected (Bank 2 Sensor 1) | Lambdasond bank 2 givare 1: ingen aktivitet |
| P0155 | belagt | Y | C | O2 Sensor Heater Circuit Malfunction (Bank 2 Sensor 1) | Lambdasond bank 2 givare 1: värmarkrets, fel |
| P0156 | belagt | Y | C | O2 Sensor Circuit Malfunction (Bank 2 Sensor 2) | Lambdasond bank 2 givare 2: krets, fel |
| P0157 | belagt | Y | C | O2 Sensor Circuit Low Voltage (Bank 2 Sensor 2) | Lambdasond bank 2 givare 2: låg spänning |
| P0158 | belagt | Y | C | O2 Sensor Circuit High Voltage (Bank 2 Sensor 2) | Lambdasond bank 2 givare 2: hög spänning |
| P0159 | kandidat | ? | C | Lambda sensor aging downstream bank 2 | Lambdasond efter katalysatorn åldrad, bank 2 |
| P0160 | belagt | Y | C | O2 Sensor Circuit No Activity Detected (Bank 2 Sensor 2) | Lambdasond bank 2 givare 2: ingen aktivitet |
| P0161 | belagt | Y | C | O2 Sensor Heater Circuit Malfunction (Bank 2 Sensor 2) | Lambdasond bank 2 givare 2: värmarkrets, fel |
| P0170 | belagt | Y | C | Fuel Trim Malfunction (Bank 1) | Bränsletrim, fel (bank 1) |
| P0171 | belagt | Y | C | System too Lean (Bank 1) | För magert (bank 1) |
| P0172 | belagt | Y | C | System too Rich (Bank 1) | För fett (bank 1) |
| P0173 | belagt | Y | C | Fuel Trim Malfunction (Bank 2) | Bränsletrim, fel (bank 2) |
| P0174 | belagt | Y | C | System too Lean (Bank 2) | För magert (bank 2) |
| P0175 | belagt | Y | C | System too Rich (Bank 2) | För fett (bank 2) |
| P0201 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 1 | Insprutare cylinder 1, krets fel |
| P0202 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 2 | Insprutare cylinder 2, krets fel |
| P0203 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 3 | Insprutare cylinder 3, krets fel |
| P0204 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 4 | Insprutare cylinder 4, krets fel |
| P0205 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 5 | Insprutare cylinder 5, krets fel |
| P0206 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 6 | Insprutare cylinder 6, krets fel |
| P0207 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 7 | Insprutare cylinder 7, krets fel |
| P0208 | belagt | Y | A | Injector Circuit Malfunction - Cylinder 8 | Insprutare cylinder 8, krets fel |
| P0261 | belagt | Y | A | Cylinder 1 Injector Circuit Low | Insprutare cylinder 1, krets låg |
| P0262 | belagt | Y | A | Cylinder 1 Injector Circuit High | Insprutare cylinder 1, krets hög |
| P0264 | belagt | Y | A | Cylinder 2 Injector Circuit Low | Insprutare cylinder 2, krets låg |
| P0265 | belagt | Y | A | Cylinder 2 Injector Circuit High | Insprutare cylinder 2, krets hög |
| P0267 | belagt | Y | A | Cylinder 3 Injector Circuit Low | Insprutare cylinder 3, krets låg |
| P0268 | belagt | Y | A | Cylinder 3 Injector Circuit High | Insprutare cylinder 3, krets hög |
| P0270 | belagt | Y | A | Cylinder 4 Injector Circuit Low | Insprutare cylinder 4, krets låg |
| P0271 | belagt | Y | A | Cylinder 4 Injector Circuit High | Insprutare cylinder 4, krets hög |
| P0273 | belagt | Y | A | Cylinder 5 Injector Circuit Low | Insprutare cylinder 5, krets låg |
| P0274 | belagt | Y | A | Cylinder 5 Injector Circuit High | Insprutare cylinder 5, krets hög |
| P0276 | belagt | Y | A | Cylinder 6 Injector Circuit Low | Insprutare cylinder 6, krets låg |
| P0277 | belagt | Y | A | Cylinder 6 Injector Circuit High | Insprutare cylinder 6, krets hög |
| P0279 | belagt | Y | A | Cylinder 7 Injector Circuit Low | Insprutare cylinder 7, krets låg |
| P0280 | belagt | Y | A | Cylinder 7 Injector Circuit High | Insprutare cylinder 7, krets hög |
| P0282 | belagt | Y | A | Cylinder 8 Injector Circuit Low | Insprutare cylinder 8, krets låg |
| P0283 | belagt | Y | A | Cylinder 8 Injector Circuit High | Insprutare cylinder 8, krets hög |
| P0300 | belagt | Y | C | Random/Multiple Cylinder Misfire Detected | Misständning, slumpmässig/flera cylindrar |
| P0301 | belagt | Y | C | Cylinder 1 Misfire Detected | Misständning cylinder 1 |
| P0302 | belagt | Y | C | Cylinder 2 Misfire Detected | Misständning cylinder 2 |
| P0303 | belagt | Y | C | Cylinder 3 Misfire Detected | Misständning cylinder 3 |
| P0304 | belagt | Y | C | Cylinder 4 Misfire Detected | Misständning cylinder 4 |
| P0305 | belagt | Y | C | Cylinder 5 Misfire Detected | Misständning cylinder 5 |
| P0306 | belagt | Y | C | Cylinder 6 Misfire Detected | Misständning cylinder 6 |
| P0307 | belagt | Y | C | Cylinder 7 Misfire Detected | Misständning cylinder 7 |
| P0308 | belagt | Y | C | Cylinder 8 Misfire Detected | Misständning cylinder 8 |
| P0325 | belagt | N | B | Knock Sensor 1 Circuit Malfunction (Bank 1 or Single Sensor) | Knackgivare 1 (bank 1), krets, fel |
| P0327 | belagt | N | B | Knock Sensor 1 Circuit Low Input (Bank 1 or Single Sensor) | Knackgivare 1 (bank 1), krets, låg signal |
| P0328 | belagt | N | B | Knock Sensor 1 Circuit High Input (Bank 1 or Single Sensor) | Knackgivare 1 (bank 1), krets, hög signal |
| P0330 | belagt | N | B | Knock Sensor 2 Circuit Malfunction (Bank 2) | Knackgivare 2 (bank 2), krets, fel |
| P0332 | belagt | N | B | Knock Sensor 2 Circuit Low Input (Bank 2) | Knackgivare 2 (bank 2), krets, låg signal |
| P0333 | belagt | N | B | Knock Sensor 2 Circuit High Input (Bank 2) | Knackgivare 2 (bank 2), krets, hög signal |
| P0335 | belagt | Y | A | Crankshaft Position Sensor A Circuit Malfunction | Vevaxelgivare A, krets fel |
| P0336 | belagt | Y | A | Crankshaft Position Sensor A Circuit Range/Performance | Vevaxelgivare A, krets utanför område/funktion |
| P0340 | belagt | Y | A | Camshaft Position Sensor Circuit Malfunction | Kamaxelgivare, krets fel |
| P0412 | kandidat | ? | D | Secondary air valve power stage fault | Sekundärluftventil, slutsteg fel |
| P0413 | kandidat | ? | D | Secondary air valve power stage fault | Sekundärluftventil, slutsteg fel |
| P0414 | kandidat | ? | D | Secondary air valve power stage fault | Sekundärluftventil, slutsteg fel |
| P0418 | kandidat | ? | D | Secondary air pump power stage (relay) fault | Sekundärluftpump, slutsteg (relä) fel |
| P0420 | belagt | Y | C | Catalyst System Efficiency Below Threshold (Bank 1) | Katalysatorns verkningsgrad under gränsvärdet (bank 1) |
| P0430 | belagt | Y | C | Catalyst System Efficiency Below Threshold (Bank 2) | Katalysatorns verkningsgrad under gränsvärdet (bank 2) |
| P0440 | belagt | Y | C | Evaporative Emission Control System Malfunction | Avdunstningssystem (EVAP), fel |
| P0441 | belagt | Y | C | Evaporative Emission Control System Incorrect Purge Flow | Avdunstningssystem (EVAP), felaktigt renflöde |
| P0442 | belagt | Y | C | Evaporative Emission Control System Leak Detected (small leak) | Avdunstningssystem (EVAP), läcka upptäckt (liten) |
| P0443 | belagt | Y | C | Evaporative Emission Control System Purge Control Valve Circuit Malfunction | Avdunstningssystem (EVAP), renventil, krets fel |
| P0444 | belagt | Y | C | Evaporative Emission Control System Purge Control Valve Circuit Open | Avdunstningssystem (EVAP), renventil, krets bruten |
| P0445 | belagt | Y | C | Evaporative Emission Control System Purge Control Valve Circuit Shorted | Avdunstningssystem (EVAP), renventil, krets kortsluten |
| P0446 | belagt | Y | C | Evaporative Emission Control System Vent Control Circuit Malfunction | Avdunstningssystem (EVAP), ventilationsstyrning, krets fel |
| P0447 | belagt | Y | C | Evaporative Emission Control System Vent Control Circuit Open | Avdunstningssystem (EVAP), ventilationsstyrning, krets bruten |
| P0448 | belagt | Y | C | Evaporative Emission Control System Vent Control Circuit Shorted | Avdunstningssystem (EVAP), ventilationsstyrning, krets kortsluten |
| P0449 | belagt | Y | C | Evaporative Emission Control System Vent Valve/Solenoid Circuit Malfunction | Avdunstningssystem (EVAP), ventilationsventil/solenoid, krets fel |
| P0450 | belagt | Y | C | Evaporative Emission Control System Pressure Sensor Malfunction | Avdunstningssystem (EVAP), trycksensor, fel |
| P0451 | belagt | Y | C | Evaporative Emission Control System Pressure Sensor Range/Performance | Avdunstningssystem (EVAP), trycksensor, utanför område/funktion |
| P0452 | belagt | Y | C | Evaporative Emission Control System Pressure Sensor Low Input | Avdunstningssystem (EVAP), trycksensor, låg signal |
| P0453 | belagt | Y | C | Evaporative Emission Control System Pressure Sensor High Input | Avdunstningssystem (EVAP), trycksensor, hög signal |
| P0455 | belagt | Y | C | Evaporative Emission Control System Leak Detected (gross leak) | Avdunstningssystem (EVAP), läcka upptäckt (stor) |
| P0460 | belagt | N | A | Fuel Level Sensor Circuit Malfunction | Bränslenivågivare, krets, fel |
| P0461 | belagt | N | A | Fuel Level Sensor Circuit Range/Performance | Bränslenivågivare, krets, utanför område/funktion |
| P0462 | belagt | N | A | Fuel Level Sensor Circuit Low Input | Bränslenivågivare, krets, låg signal |
| P0463 | belagt | N | A | Fuel Level Sensor Circuit High Input | Bränslenivågivare, krets, hög signal |
| P0500 | belagt | Y | B | Vehicle Speed Sensor Malfunction | Hastighetsgivare, fel |
| P0501 | belagt | Y | B | Vehicle Speed Sensor Range/Performance | Hastighetsgivare, utanför område/funktion |
| P0502 | belagt | Y | B | Vehicle Speed Sensor Circuit Low Input | Hastighetsgivare, krets låg signal |
| P0505 | belagt | Y | A | Idle Control System Malfunction | Tomgångsreglering, fel |
| P0560 | belagt | N | A | System Voltage Malfunction | Systemspänning fel |
| P0561 | belagt | N | A | System Voltage Unstable | Systemspänning instabil |
| P0562 | belagt | N | A | System Voltage Low | Systemspänning låg |
| P0563 | belagt | N | A | System Voltage High | Systemspänning hög |
| P0600 | belagt | Y | A | Serial Communication Link Malfunction | Seriell kommunikationslänk, fel |
| P0601 | belagt | Y | A | Internal Control Module Memory Check Sum Error | Styrenhetens minne, kontrollsummefel |
| P0603 | belagt | Y | A | Internal Control Module Keep Alive Memory (RAM) Error | Styrenhetens kvarhållningsminne (KAM), fel |
| P0604 | belagt | Y | A | Internal Control Module Random Access Memory (RAM) Error | Styrenhetens arbetsminne (RAM), fel |
| P0606 | belagt | N | A | PCM Processor Fault | Styrenhetens processor, fel |
| P0650 | belagt | N | A | Malfunction Indicator Lamp (MIL) Control Circuit Malfunction | Motorlampan (MIL), styrkrets fel |
| P0654 | belagt | N | A | Engine RPM Output Circuit Malfunction | Varvtalsutgång, krets fel |
| P0703 | kandidat | ? | – | Solenoid valve lockup clutch check (S/C to +12V) (gearbox) | Magnetventil för låsningskopplingen, kontroll (kortslutning till +12 V) (växellåda) |
| P0705 | kandidat | ? | – | Position switch monitoring (gearbox) | Lägesomkopplare (växelväljare), övervakning (växellåda) |
| P0721 | kandidat | ? | – | Downshift safety monitoring (gearbox) | Nedväxlingsskydd, övervakning (växellåda) |
| P0722 | kandidat | ? | – | Stall speed monitoring (gearbox) | Stallvarvtal, övervakning (växellåda) |
| P0731 | kandidat | ? | – | Gear ratio monitoring (1st gear) (gearbox) | Utväxling, övervakning (1:a växeln) (växellåda) |
| P0733 | kandidat | ? | – | Gear ratio monitoring (3rd gear) (gearbox) | Utväxling, övervakning (3:a växeln) (växellåda) |
| P0734 | kandidat | ? | – | Gear ratio monitoring (4th gear) (gearbox) | Utväxling, övervakning (4:a växeln) (växellåda) |
| P0741 | kandidat | ? | – | Lock-up clutch monitoring (gearbox) | Låsningskoppling, övervakning (växellåda) |
| P0743 | kandidat | ? | – | Solenoid valve lockup clutch monitoring (S/C to Ground or O/C) (gearbox) | Magnetventil för låsningskopplingen, övervakning (kortslutning till jord eller avbrott) (växellåda) |
| P0748 | kandidat | ? | – | Pressure regulator check (S/C to +12V) / Pressure regulator monitoring (S/C to Ground or O/C) (gearbox) | Tryckregulator, kontroll (kortslutning till +12 V) / Tryckregulator, övervakning (kortslutning till jord eller avbrott) (växellåda) |
| P0753 | kandidat | ? | – | Solenoid valve 1 check (S/C to +12V) / Solenoid valve 1 monitoring (S/C to Ground or O/C) (gearbox) | Magnetventil 1, kontroll (kortslutning till +12 V) / Magnetventil 1, övervakning (kortslutning till jord eller avbrott) (växellåda) |
| P0758 | kandidat | ? | – | Solenoid valve 2 check (S/C to +12V) / Solenoid valve 2 monitoring (S/C to Ground or O/C) (gearbox) | Magnetventil 2, kontroll (kortslutning till +12 V) / Magnetventil 2, övervakning (kortslutning till jord eller avbrott) (växellåda) |
| P1129 | belagt | Y | C | O2 Sensors Swapped Bank to Bank (Sensor 1) | Lambdasonder förväxlade mellan bankerna (givare 1) |
| P1170 | belagt | Y | C | Downstream Fuel Trim Malfunction (Bank 1) | Bränsletrim efter katalysatorn, fel (bank 1) |
| P1171 | belagt | Y | B | System Too Lean Bank A | För magert, bank A |
| P1172 | belagt | Y | B | System too rich bank A and bank B | För fett, bank A och bank B |
| P1173 | belagt | Y | C | Downstream Fuel Trim Malfunction (Bank 2) | Bränsletrim efter katalysatorn, fel (bank 2) |
| P1174 | belagt | Y | B | System Too Lean Bank B | För magert, bank B |
| P1175 | belagt | Y | B | System Too Rich Bank B | För fett, bank B |
| P1230 | belagt | N | A | Fuel Pump Relay Malfunction | Bränslepumpsrelä, fel |
| P1231 | belagt | N | A | Fuel Pump Relay Circuit Low | Bränslepumpsrelä, krets låg |
| P1232 | belagt | N | A | Fuel Pump Relay Circuit High | Bränslepumpsrelä, krets hög |
| P1300 | belagt | Y | C | Misfire Detected Sufficient to Cause Catalyst Damage | Misständning som kan skada katalysatorn |
| P1319 | belagt | N | C | Misfire Detected at Low Fuel Level | Misständning vid låg bränslenivå |
| P1412 | kandidat | ? | D | Secondary air system fault bank 1 | Sekundärluftsystem, fel, bank 1 |
| P1413 | kandidat | ? | D | Secondary air system fault bank 1 | Sekundärluftsystem, fel, bank 1 |
| P1414 | kandidat | ? | D | Secondary air system fault bank 1 | Sekundärluftsystem, fel, bank 1 |
| P1509 | belagt | Y | A | IACV Opening Coil Malfunction | Tomgångsventil (IACV), öppningsspole fel |
| P1510 | belagt | Y | A | IACV - Opening Coil Circuit Malfunction | Tomgångsventil (IACV), öppningsspole, krets fel |
| P1513 | belagt | Y | A | IACV - Opening Coil Circuit Low | Tomgångsventil (IACV), öppningsspole, krets låg |
| P1514 | belagt | Y | A | IACV Opening Coil Circuit High | Tomgångsventil (IACV), öppningsspole, krets hög |
| P1535 | belagt | N | A | Air Conditioning Compressor Request Malfunction | AC-kompressorbegäran, fel |
| P1536 | belagt | N | A | Air Conditioning Compressor Request Range / Performance | AC-kompressorbegäran, utanför område/funktion |
| P1537 | belagt | N | A | Air Conditioning Compressor Request Low Input | AC-kompressorbegäran, låg signal |
| P1538 | belagt | N | A | Air Conditioning Compressor Request High Input | AC-kompressorbegäran, hög signal |
| P1550 | belagt | Y | A | IACV - Closing Coil Malfunction | Tomgångsventil (IACV), stängningsspole fel |
| P1551 | belagt | Y | A | IACV - Closing Coil Circuit Malfunction | Tomgångsventil (IACV), stängningsspole, krets fel |
| P1552 | belagt | Y | A | IACV - Closing Coil Circuit Low | Tomgångsventil (IACV), stängningsspole, krets låg |
| P1553 | belagt | Y | A | IACV - Closing Coil Circuit High | Tomgångsventil (IACV), stängningsspole, krets hög |
| P1562 | kandidat | ? | – | Battery supply check | Batterimatning, kontroll |
| P1590 | belagt | N | A | ABS Rough Road Signal Circuit Malfunction | ABS-signal för ojämnt underlag, krets fel |
| P1591 | belagt | N | A | ABS Rough Road Signal Circuit Low | ABS-signal för ojämnt underlag, krets låg |
| P1592 | belagt | N | A | ABS Rough Road Signal Circuit High | ABS-signal för ojämnt underlag, krets hög |
| P1601 | kandidat | ? | – | EEPROM Fault (Checksum fault) | EEPROM-fel (kontrollsumma) |
| P1606 | kandidat | ? | – | EEPROM Fault (Communication fault) / Watch dog check | EEPROM-fel (kommunikation) / Vakthund (watchdog), kontroll |
| P1612 | kandidat | ? | – | Highside switch control cannot switch on or has S/C to ground | Högsidesbrytare kan inte slå till eller är kortsluten till jord |
| P1613 | kandidat | ? | – | Highside switch control cannot switch off or has S/C to +12V | Högsidesbrytare kan inte slå från eller är kortsluten till +12 V |
| P1663 | belagt | N | A | Throttle Angle / Torque Signal Circuit Malfunction | Gasspjällsvinkel-/momentsignal, krets fel |
| P1664 | belagt | N | A | Throttle Angle / Torque Signal Circuit Low | Gasspjällsvinkel-/momentsignal, krets låg |
| P1665 | belagt | N | A | Throttle Angle / Torque Signal Circuit High | Gasspjällsvinkel-/momentsignal, krets hög |
| P1666 | belagt | N | A | Engine Anti Theft Signal Circuit Malfunction | Startspärrsignal (immobiliser), krets fel |
| P1667 | belagt | N | A | Engine Anti Theft Signal Circuit Low | Startspärrsignal (immobiliser), krets låg |
| P1668 | belagt | N | A | Engine Anti Theft Signal Circuit High | Startspärrsignal (immobiliser), krets hög |
| P1669 | belagt | Y | B | Engine Control Module Cooling Fan Circuit Malfunction | Styrenhetens kylfläkt, krets fel |
| P1670 | belagt | Y | B | Engine Control Module Cooling Fan Circuit Low | Styrenhetens kylfläkt, krets låg |
| P1671 | belagt | Y | B | Engine Control Module Cooling Fan Circuit High | Styrenhetens kylfläkt, krets hög |
| P1672 | belagt | N | A | Engine Anti Theft Signal Wrong Code Received | Startspärrsignal, fel kod mottagen |
| P1673 | belagt | N | A | Engine Anti Theft Signal New Engine Control Module Not Configured | Startspärrsignal, ny styrenhet inte konfigurerad |
| P1674 | belagt | N | A | Engine Anti Theft Signal | Startspärrsignal |
| P1700 | belagt | N | C | Transfer Box Indicated Range - Performance | Fördelningslådans indikerade läge (hög/låg), utanför område/funktion |
| P1701 | belagt | Y | B | Transfer box has signalled a fault condition to the Engine Control Module | Fördelningslådan har signalerat ett fel till motorstyrningen |
| P1702 | belagt | Y | B | Transfer Box - Signal Line Communication Frame Error | Fördelningslådans länk, ramfel i kommunikationen |
| P1703 | belagt | Y | B | Transfer box link - signal line permanently high | Fördelningslådans länk, signalledningen ständigt hög |
| P1705 | kandidat | ? | – | High/Low range sensing | Avkänning hög/låg växel (fördelningslådan) |
| P1708 | belagt | Y | B | Transfer box link - signal line permanently at ground | Fördelningslådans länk, signalledningen ständigt jordad |
| P1776 | belagt | N | B | Transmission Control System Torque Interface Malfunction | Växellådans styrsystem, momentgränssnitt fel |
| P1810 | kandidat | ? | – | MES1 / MES2 | MES1 (betydelse okänd) / MES2 (betydelse okänd) |
| P1841 | kandidat | ? | – | CAN bus monitoring | CAN-buss, övervakning |
| P1842 | kandidat | ? | – | CAN level monitoring | CAN-nivå, övervakning |
| P1843 | kandidat | ? | – | CAN timeout monitoring | CAN-timeout, övervakning |
| P1884 | kandidat | ? | – | CAN Message MD_IND invalid (FFh) / CAN Message MD_IND invalid (flag F_TL_MES) / CAN message MD_REIB invalid (FFh) / CAN Message N_MOT invalid (flag F_N_MOT) / CAN message T_MOT (Engine temp) invalid (FFh) / CAN message V3 (road speed) invalid (FFh) / CAN message WFPDK (DKI) invalid (FFh) | CAN-meddelande MD_IND ogiltigt (FFh) / CAN-meddelande MD_IND ogiltigt (flagga F_TL_MES) / CAN-meddelande MD_REIB ogiltigt (FFh) / CAN-meddelande N_MOT ogiltigt (flagga F_N_MOT) / CAN-meddelande T_MOT (motortemp) ogiltigt (FFh) / CAN-meddelande V3 (hastighet) ogiltigt (FFh) / CAN-meddelande WFPDK (DKI) ogiltigt (FFh) |

## Detail variants (forum list, kandidat)

The ECU sets the same P-code for several sub-faults. The forum list names them:

| Code | English | Svenska |
|---|---|---|
| P0101 | Air flow to throttle angle cross check fault — signal implausible | Luftflöde mot gasspjällsvinkel, korskontroll fel — signal orimlig |
| P0102 | Mass air flow sensor fault — signal below minimum | Luftmassemätare, fel — signal under minimum |
| P0103 | Mass air flow sensor fault — signal above maximum | Luftmassemätare, fel — signal över maximum |
| P0112 | Intake-air temperature sensor fault (in MAFS) — signal below minimum | Insugsluftens temperaturgivare (i luftmassemätaren), fel — signal under minimum |
| P0113 | Intake-air temperature sensor fault (in MAFS) — signal above maximum | Insugsluftens temperaturgivare (i luftmassemätaren), fel — signal över maximum |
| P0116 | Engine coolant temperature sensor input fault — signal implausible | Kylvätskans temperaturgivare, insignal fel — signal orimlig |
| P0117 | Engine coolant temperature sensor input fault — signal below minimum | Kylvätskans temperaturgivare, insignal fel — signal under minimum |
| P0118 | Engine coolant temperature sensor input fault — signal above maximum | Kylvätskans temperaturgivare, insignal fel — signal över maximum |
| P0122 | Plausibility check - throttle angle — signal below minimum | Rimlighetskontroll, gasspjällsvinkel — signal under minimum |
| P0123 | Plausibility check - throttle angle — signal above maximum | Rimlighetskontroll, gasspjällsvinkel — signal över maximum |
| P0130 | Lambda sensor upstream catalyst bank 1 — signal implausible | Lambdasond före katalysatorn, bank 1 — signal orimlig |
| P0132 | Lambda sensor upstream catalyst bank 1 — signal above maximum | Lambdasond före katalysatorn, bank 1 — signal över maximum |
| P0133 | Lambda sensor aging tp bank 1 — signal above maximum | Lambdasond åldrad (tp), bank 1 — signal över maximum |
| P0133 | Lambda sensor aging tp bank 1 — signal below minimum | Lambdasond åldrad (tp), bank 1 — signal under minimum |
| P0134 | Lambda sensor upstream catalyst bank 1 — signal missing | Lambdasond före katalysatorn, bank 1 — signal saknas |
| P0135 | Oxy Sensor Heater Upstream Cat bank 1 — signal above maximum | Lambdasondvärmare före katalysatorn, bank 1 — signal över maximum |
| P0135 | Oxy Sensor Heater Upstream Cat bank 1 — signal below minimum | Lambdasondvärmare före katalysatorn, bank 1 — signal under minimum |
| P0136 | Lambda sensor downstream catalyst bank 1 — signal implausible | Lambdasond efter katalysatorn, bank 1 — signal orimlig |
| P0137 | Lambda sensor downstream catalyst bank 1 — signal below minimum | Lambdasond efter katalysatorn, bank 1 — signal under minimum |
| P0138 | Lambda sensor downstream catalyst bank 1 — signal above maximum | Lambdasond efter katalysatorn, bank 1 — signal över maximum |
| P0139 | Lambda sensor aging downstream bank 1 — signal above maximum | Lambdasond efter katalysatorn åldrad, bank 1 — signal över maximum |
| P0139 | Lambda sensor aging downstream bank 1 — signal below minimum | Lambdasond efter katalysatorn åldrad, bank 1 — signal under minimum |
| P0140 | Lambda sensor downstream catalyst bank 1 — signal missing | Lambdasond efter katalysatorn, bank 1 — signal saknas |
| P0141 | Oxy Sensor Heater Downstream Cat bank 1 — signal above maximum | Lambdasondvärmare efter katalysatorn, bank 1 — signal över maximum |
| P0141 | Oxy Sensor Heater Downstream Cat bank 1 — signal below minimum | Lambdasondvärmare efter katalysatorn, bank 1 — signal under minimum |
| P0150 | Lambda sensor upstream catalyst bank 2 — signal implausible | Lambdasond före katalysatorn, bank 2 — signal orimlig |
| P0152 | Lambda sensor upstream catalyst bank 2 — signal above maximum | Lambdasond före katalysatorn, bank 2 — signal över maximum |
| P0153 | Lambda sensor aging tp bank 2 — signal above maximum | Lambdasond åldrad (tp), bank 2 — signal över maximum |
| P0153 | Lambda sensor aging tp bank 2 — signal below minimum | Lambdasond åldrad (tp), bank 2 — signal under minimum |
| P0154 | Lambda sensor upstream catalyst bank 2 — signal missing | Lambdasond före katalysatorn, bank 2 — signal saknas |
| P0155 | Oxy Sensor Heater Upstream Cat bank 2 — signal above maximum | Lambdasondvärmare före katalysatorn, bank 2 — signal över maximum |
| P0155 | Oxy Sensor Heater Upstream Cat bank 2 — signal below minimum | Lambdasondvärmare före katalysatorn, bank 2 — signal under minimum |
| P0156 | Lambda sensor downstream catalyst bank 2 — signal implausible | Lambdasond efter katalysatorn, bank 2 — signal orimlig |
| P0157 | Lambda sensor downstream catalyst bank 2 — signal below minimum | Lambdasond efter katalysatorn, bank 2 — signal under minimum |
| P0158 | Lambda sensor downstream catalyst bank 2 — signal above maximum | Lambdasond efter katalysatorn, bank 2 — signal över maximum |
| P0159 | Lambda sensor aging downstream bank 2 — signal above maximum | Lambdasond efter katalysatorn åldrad, bank 2 — signal över maximum |
| P0159 | Lambda sensor aging downstream bank 2 — signal below minimum | Lambdasond efter katalysatorn åldrad, bank 2 — signal under minimum |
| P0160 | Lambda sensor downstream catalyst bank 2 — signal missing | Lambdasond efter katalysatorn, bank 2 — signal saknas |
| P0161 | Oxy Sensor Heater Downstream Cat bank 2 — signal above maximum | Lambdasondvärmare efter katalysatorn, bank 2 — signal över maximum |
| P0161 | Oxy Sensor Heater Downstream Cat bank 2 — signal below minimum | Lambdasondvärmare efter katalysatorn, bank 2 — signal under minimum |
| P0171 | Additive adaptive mixture correction TRA bank 1 — signal above maximum | Additiv adaptiv blandningskorrigering (TRA), bank 1 — signal över maximum |
| P0171 | Mixture adaption factor FRA bank 1 — signal above maximum | Blandningsadaptionsfaktor (FRA), bank 1 — signal över maximum |
| P0172 | Additive adaptive mixture correction TRA bank 1 — signal below minimum | Additiv adaptiv blandningskorrigering (TRA), bank 1 — signal under minimum |
| P0172 | Mixture adaption factor FRA bank 1 — signal below minimum | Blandningsadaptionsfaktor (FRA), bank 1 — signal under minimum |
| P0174 | Additive adaptive mixture correction TRA bank 2 — signal above maximum | Additiv adaptiv blandningskorrigering (TRA), bank 2 — signal över maximum |
| P0174 | Mixture adaption factor FRA bank 2 — signal above maximum | Blandningsadaptionsfaktor (FRA), bank 2 — signal över maximum |
| P0175 | Additive adaptive mixture correction TRA bank 2 — signal below minimum | Additiv adaptiv blandningskorrigering (TRA), bank 2 — signal under minimum |
| P0175 | Mixture adaption factor FRA bank 2 — signal below minimum | Blandningsadaptionsfaktor (FRA), bank 2 — signal under minimum |
| P0201 | Fuel Injector fault - cylinder 1 — signal missing | Insprutare, fel, cylinder 1 — signal saknas |
| P0202 | Fuel Injector fault - cylinder 2 — signal missing | Insprutare, fel, cylinder 2 — signal saknas |
| P0203 | Fuel Injector fault - cylinder 3 — signal missing | Insprutare, fel, cylinder 3 — signal saknas |
| P0204 | Fuel Injector fault - cylinder 4 — signal missing | Insprutare, fel, cylinder 4 — signal saknas |
| P0205 | Fuel Injector fault - cylinder 5 — signal missing | Insprutare, fel, cylinder 5 — signal saknas |
| P0206 | Fuel Injector fault - cylinder 6 — signal missing | Insprutare, fel, cylinder 6 — signal saknas |
| P0207 | Fuel Injector fault - cylinder 7 — signal missing | Insprutare, fel, cylinder 7 — signal saknas |
| P0208 | Fuel Injector fault - cylinder 8 — signal missing | Insprutare, fel, cylinder 8 — signal saknas |
| P0261 | Fuel Injector fault - cylinder 1 — signal below minimum | Insprutare, fel, cylinder 1 — signal under minimum |
| P0262 | Fuel Injector fault - cylinder 1 — signal above maximum | Insprutare, fel, cylinder 1 — signal över maximum |
| P0264 | Fuel Injector fault - cylinder 2 — signal below minimum | Insprutare, fel, cylinder 2 — signal under minimum |
| P0265 | Fuel Injector fault - cylinder 2 — signal above maximum | Insprutare, fel, cylinder 2 — signal över maximum |
| P0267 | Fuel Injector fault - cylinder 3 — signal below minimum | Insprutare, fel, cylinder 3 — signal under minimum |
| P0268 | Fuel Injector fault - cylinder 3 — signal above maximum | Insprutare, fel, cylinder 3 — signal över maximum |
| P0270 | Fuel Injector fault - cylinder 4 — signal below minimum | Insprutare, fel, cylinder 4 — signal under minimum |
| P0271 | Fuel Injector fault - cylinder 4 — signal above maximum | Insprutare, fel, cylinder 4 — signal över maximum |
| P0273 | Fuel Injector fault - cylinder 5 — signal below minimum | Insprutare, fel, cylinder 5 — signal under minimum |
| P0274 | Fuel Injector fault - cylinder 5 — signal above maximum | Insprutare, fel, cylinder 5 — signal över maximum |
| P0276 | Fuel Injector fault - cylinder 6 — signal below minimum | Insprutare, fel, cylinder 6 — signal under minimum |
| P0277 | Fuel Injector fault - cylinder 6 — signal above maximum | Insprutare, fel, cylinder 6 — signal över maximum |
| P0279 | Fuel Injector fault - cylinder 7 — signal below minimum | Insprutare, fel, cylinder 7 — signal under minimum |
| P0280 | Fuel Injector fault - cylinder 7 — signal above maximum | Insprutare, fel, cylinder 7 — signal över maximum |
| P0282 | Fuel Injector fault - cylinder 8 — signal below minimum | Insprutare, fel, cylinder 8 — signal under minimum |
| P0283 | Fuel Injector fault - cylinder 8 — signal above maximum | Insprutare, fel, cylinder 8 — signal över maximum |
| P0300 | Emission relevant misfire multiple cylinders — signal above maximum | Utsläppspåverkande misständning, flera cylindrar — signal över maximum |
| P0301 | Catalyst damaging misfire cyl 1 — signal above maximum | Katalysatorskadande misständning, cylinder 1 — signal över maximum |
| P0301 | Emission relevant misfire cyl 1 — signal above maximum | Utsläppspåverkande misständning, cylinder 1 — signal över maximum |
| P0302 | Catalyst damaging misfire cyl 2 — signal above maximum | Katalysatorskadande misständning, cylinder 2 — signal över maximum |
| P0302 | Emission relevant misfire cyl 2 — signal above maximum | Utsläppspåverkande misständning, cylinder 2 — signal över maximum |
| P0303 | Catalyst damaging misfire cyl 3 — signal above maximum | Katalysatorskadande misständning, cylinder 3 — signal över maximum |
| P0303 | Emission relevant misfire cyl 3 — signal above maximum | Utsläppspåverkande misständning, cylinder 3 — signal över maximum |
| P0304 | Catalyst damaging misfire cyl 4 — signal above maximum | Katalysatorskadande misständning, cylinder 4 — signal över maximum |
| P0304 | Emission relevant misfire cyl 4 — signal above maximum | Utsläppspåverkande misständning, cylinder 4 — signal över maximum |
| P0305 | Catalyst damaging misfire cyl 5 — signal above maximum | Katalysatorskadande misständning, cylinder 5 — signal över maximum |
| P0305 | Emission relevant misfire cyl 5 — signal above maximum | Utsläppspåverkande misständning, cylinder 5 — signal över maximum |
| P0306 | Catalyst damaging misfire cyl 6 — signal above maximum | Katalysatorskadande misständning, cylinder 6 — signal över maximum |
| P0306 | Emission relevant misfire cyl 6 — signal above maximum | Utsläppspåverkande misständning, cylinder 6 — signal över maximum |
| P0307 | Catalyst damaging misfire cyl 7 — signal above maximum | Katalysatorskadande misständning, cylinder 7 — signal över maximum |
| P0307 | Emission relevant misfire cyl 7 — signal above maximum | Utsläppspåverkande misständning, cylinder 7 — signal över maximum |
| P0308 | Catalyst damaging misfire cyl 8 — signal above maximum | Katalysatorskadande misständning, cylinder 8 — signal över maximum |
| P0308 | Emission relevant misfire cyl 8 — signal above maximum | Utsläppspåverkande misständning, cylinder 8 — signal över maximum |
| P0327 | Knock sensor fault bank 1 — signal below minimum | Knackgivare, fel, bank 1 — signal under minimum |
| P0328 | Knock sensor fault bank 1 — signal above maximum | Knackgivare, fel, bank 1 — signal över maximum |
| P0332 | Knock sensor fault bank 2 — signal below minimum | Knackgivare, fel, bank 2 — signal under minimum |
| P0333 | Knock sensor fault bank 2 — signal above maximum | Knackgivare, fel, bank 2 — signal över maximum |
| P0335 | Reference mark detector fault (Reluctor wheel) — signal implausible | Referensmärkesgivare, fel (pulshjul) — signal orimlig |
| P0336 | Crank sensor tooth fault (flywheel teeth) — signal implausible | Vevaxelgivare, tandfel (svänghjulets kuggar) — signal orimlig |
| P0340 | Camshaft sensor fault/Valve timing error — signal implausible | Kamaxelgivare fel / ventiltidsfel — signal orimlig |
| P0412 | Secondary air valve power stage fault — signal above maximum | Sekundärluftventil, slutsteg fel — signal över maximum |
| P0413 | Secondary air valve power stage fault — signal missing | Sekundärluftventil, slutsteg fel — signal saknas |
| P0414 | Secondary air valve power stage fault — signal below minimum | Sekundärluftventil, slutsteg fel — signal under minimum |
| P0418 | Secondary air pump power stage (relay) fault — signal missing | Sekundärluftpump, slutsteg (relä) fel — signal saknas |
| P0418 | Secondary air pump power stage (relay) fault — signal above maximum | Sekundärluftpump, slutsteg (relä) fel — signal över maximum |
| P0418 | Secondary air pump power stage (relay) fault — signal below minimum | Sekundärluftpump, slutsteg (relä) fel — signal under minimum |
| P0420 | Catalyst deteriorated bank 1 — signal below minimum | Katalysator försämrad, bank 1 — signal under minimum |
| P0430 | Catalyst deteriorated bank 2 — signal below minimum | Katalysator försämrad, bank 2 — signal under minimum |
| P0440 | Evaporative control system fault — signal above maximum | Avdunstningssystem, fel — signal över maximum |
| P0441 | Evaporative control system fault — signal below minimum | Avdunstningssystem, fel — signal under minimum |
| P0442 | Evaporative control system - small leak detected — signal below minimum | Avdunstningssystem, liten läcka upptäckt — signal under minimum |
| P0443 | Canister purge valve fault (power stage) — signal above maximum | Kolfiltrets renventil, fel (slutsteg) — signal över maximum |
| P0444 | Canister purge valve fault (power stage) — signal missing | Kolfiltrets renventil, fel (slutsteg) — signal saknas |
| P0445 | Canister purge valve fault (power stage) — signal below minimum | Kolfiltrets renventil, fel (slutsteg) — signal under minimum |
| P0446 | Purge canister vent valve functionality fault — signal below minimum | Kolfiltrets ventilationsventil, funktionsfel — signal under minimum |
| P0447 | Purge canister vent valve/DMTL power stage fault — signal missing | Kolfiltrets ventilationsventil/DMTL, slutsteg fel — signal saknas |
| P0448 | Purge canister vent valve/DMTL power stage fault — signal below minimum | Kolfiltrets ventilationsventil/DMTL, slutsteg fel — signal under minimum |
| P0449 | Purge canister vent valve/DMTL power stage fault — signal above maximum | Kolfiltrets ventilationsventil/DMTL, slutsteg fel — signal över maximum |
| P0451 | Fuel tank pressure sensor fault — signal implausible | Bränsletankens trycksensor, fel — signal orimlig |
| P0452 | Fuel tank pressure sensor fault — signal below minimum | Bränsletankens trycksensor, fel — signal under minimum |
| P0453 | Fuel tank pressure sensor fault — signal above maximum | Bränsletankens trycksensor, fel — signal över maximum |
| P0455 | Evaporative control system - large leak detected — signal below minimum | Avdunstningssystem, stor läcka upptäckt — signal under minimum |
| P0500 | Vehicle speed sensor signal error — signal missing | Hastighetsgivare, signalfel — signal saknas |
| P0501 | Vehicle speed sensor signal error — signal implausible | Hastighetsgivare, signalfel — signal orimlig |
| P0505 | Blocked Idle Air Control Valve — signal above maximum | Tomgångsventilen blockerad — signal över maximum |
| P0505 | Blocked Idle Air Control Valve — signal below minimum | Tomgångsventilen blockerad — signal under minimum |
| P0560 | Battery voltage not plausible — signal missing | Batterispänningen orimlig — signal saknas |
| P0562 | Battery voltage not plausible — signal below minimum | Batterispänningen orimlig — signal under minimum |
| P0563 | Battery voltage not plausible — signal above maximum | Batterispänningen orimlig — signal över maximum |
| P0600 | CAN Interface timeout Transmission Control Module — signal missing | CAN-gränssnitt, timeout mot växellådans styrenhet — signal saknas |
| P0601 | Control unit defective (ROM) — signal implausible | Styrenhet defekt (ROM) — signal orimlig |
| P0603 | Control unit defective (xRAM) — signal implausible | Styrenhet defekt (xRAM) — signal orimlig |
| P0603 | Values in fault memory not plausible — signal implausible | Värden i felminnet orimliga — signal orimlig |
| P0604 | Control unit defective (iRAM) — signal implausible | Styrenhet defekt (iRAM) — signal orimlig |
| P0606 | Knock control self test pulse fault — signal below minimum | Knackreglering, självtestpuls fel — signal under minimum |
| P0606 | Knock control self test zero pulse fault — signal implausible | Knackreglering, självtest nollpuls fel — signal orimlig |
| P0650 | Malfunction Indicator Lamp (MIL) fault — signal above maximum | Motorlampan (MIL), fel — signal över maximum |
| P0654 | Engine Speed signal (power stage) — signal below minimum | Varvtalssignal (slutsteg) — signal under minimum |
| P0748 | Pressure regulator check (S/C to +12V) | Tryckregulator, kontroll (kortslutning till +12 V) |
| P0748 | Pressure regulator monitoring (S/C to Ground or O/C) | Tryckregulator, övervakning (kortslutning till jord eller avbrott) |
| P0753 | Solenoid valve 1 check (S/C to +12V) | Magnetventil 1, kontroll (kortslutning till +12 V) |
| P0753 | Solenoid valve 1 monitoring (S/C to Ground or O/C) | Magnetventil 1, övervakning (kortslutning till jord eller avbrott) |
| P0758 | Solenoid valve 2 check (S/C to +12V) | Magnetventil 2, kontroll (kortslutning till +12 V) |
| P0758 | Solenoid valve 2 monitoring (S/C to Ground or O/C) | Magnetventil 2, övervakning (kortslutning till jord eller avbrott) |
| P1129 | Upstream oxygen sensors connected incorrectly (swapped) — signal implausible | Lambdasonderna före katalysatorn felkopplade (förväxlade) — signal orimlig |
| P1170 | Lambda sensor aging tv bank 1 — signal above maximum | Lambdasond åldrad (tv), bank 1 — signal över maximum |
| P1170 | Lambda sensor aging tv bank 1 — signal below minimum | Lambdasond åldrad (tv), bank 1 — signal under minimum |
| P1173 | Lambda sensor aging tv bank 2 — signal above maximum | Lambdasond åldrad (tv), bank 2 — signal över maximum |
| P1173 | Lambda sensor aging tv bank 2 — signal below minimum | Lambdasond åldrad (tv), bank 2 — signal under minimum |
| P1230 | Fuel pump relay fault — signal missing | Bränslepumpsrelä, fel — signal saknas |
| P1231 | Fuel pump relay fault — signal below minimum | Bränslepumpsrelä, fel — signal under minimum |
| P1232 | Fuel pump relay fault — signal above maximum | Bränslepumpsrelä, fel — signal över maximum |
| P1319 | Misfire with Low/Empty Fuel — signal above maximum | Misständning vid låg/tom bränslenivå — signal över maximum |
| P1412 | Secondary air system fault bank 1 — signal implausible | Sekundärluftsystem, fel, bank 1 — signal orimlig |
| P1413 | Secondary air system fault bank 1 — signal above maximum | Sekundärluftsystem, fel, bank 1 — signal över maximum |
| P1414 | Secondary air system fault bank 1 — signal below minimum | Sekundärluftsystem, fel, bank 1 — signal under minimum |
| P1510 | Idle Air Control Valve fault (opening) — signal missing | Tomgångsventil, fel (öppning) — signal saknas |
| P1513 | Idle Air Control Valve fault (opening) — signal below minimum | Tomgångsventil, fel (öppning) — signal under minimum |
| P1514 | Idle Air Control Valve fault (opening) — signal above maximum | Tomgångsventil, fel (öppning) — signal över maximum |
| P1535 | Compressor request plausibility fault — signal implausible | AC-kompressorbegäran, rimlighetsfel — signal orimlig |
| P1551 | Idle Air Control Valve fault (closing) — signal missing | Tomgångsventil, fel (stängning) — signal saknas |
| P1552 | Idle Air Control Valve fault (closing) — signal below minimum | Tomgångsventil, fel (stängning) — signal under minimum |
| P1553 | Idle Air Control Valve fault (closing) — signal above maximum | Tomgångsventil, fel (stängning) — signal över maximum |
| P1590 | Rough road signal implausible — signal implausible | Signalen för ojämnt underlag orimlig — signal orimlig |
| P1591 | Rough road signal implausible — signal below minimum | Signalen för ojämnt underlag orimlig — signal under minimum |
| P1592 | Rough road signal implausible — signal above maximum | Signalen för ojämnt underlag orimlig — signal över maximum |
| P1606 | EEPROM Fault (Communication fault) | EEPROM-fel (kommunikation) |
| P1606 | Watch dog check | Vakthund (watchdog), kontroll |
| P1663 | Throttle angle / Torque signal (power stage) — signal missing | Gasspjällsvinkel-/momentsignal (slutsteg) — signal saknas |
| P1664 | Throttle angle / Torque signal (power stage) — signal below minimum | Gasspjällsvinkel-/momentsignal (slutsteg) — signal under minimum |
| P1665 | Throttle angle / Torque signal (power stage) — signal above maximum | Gasspjällsvinkel-/momentsignal (slutsteg) — signal över maximum |
| P1666 | Anti-Theft Alarm serial link fault — signal implausible | Larmets seriella länk (startspärr), fel — signal orimlig |
| P1667 | Anti-Theft Alarm serial link fault — signal below minimum | Larmets seriella länk (startspärr), fel — signal under minimum |
| P1668 | Anti-Theft Alarm serial link fault — signal above maximum | Larmets seriella länk (startspärr), fel — signal över maximum |
| P1672 | Immobiliser - incorrect code — signal implausible | Startspärr, felaktig kod — signal orimlig |
| P1673 | Immobiliser - incorrect code — signal below minimum | Startspärr, felaktig kod — signal under minimum |
| P1674 | Immobiliser - incorrect code — signal above maximum | Startspärr, felaktig kod — signal över maximum |
| P1700 | Low Range signal implausible — signal implausible | Signalen för lågväxel (fördelningslådan) orimlig — signal orimlig |
| P1776 | Transmission torque signal problem — signal implausible | Växellådans momentsignal, problem — signal orimlig |
| P1810 | MES1 | MES1 (betydelse okänd) |
| P1810 | MES2 | MES2 (betydelse okänd) |
| P1884 | CAN Message MD_IND invalid (FFh) | CAN-meddelande MD_IND ogiltigt (FFh) |
| P1884 | CAN Message MD_IND invalid (flag F_TL_MES) | CAN-meddelande MD_IND ogiltigt (flagga F_TL_MES) |
| P1884 | CAN message MD_REIB invalid (FFh) | CAN-meddelande MD_REIB ogiltigt (FFh) |
| P1884 | CAN Message N_MOT invalid (flag F_N_MOT) | CAN-meddelande N_MOT ogiltigt (flagga F_N_MOT) |
| P1884 | CAN message T_MOT (Engine temp) invalid (FFh) | CAN-meddelande T_MOT (motortemp) ogiltigt (FFh) |
| P1884 | CAN message V3 (road speed) invalid (FFh) | CAN-meddelande V3 (hastighet) ogiltigt (FFh) |
| P1884 | CAN message WFPDK (DKI) invalid (FFh) | CAN-meddelande WFPDK (DKI) ogiltigt (FFh) |

## Notes

- **P0136**: RAVE: O2 sensor circuit malfunction (bank 1, sensor 2): rear sensor LH bank, stoichiometric ratio outside operating band (NAS only).  
  *Svenska:* RAVE: lambdasond, krets fel (bank 1, givare 2): bakre givaren vänster bank, stökiometriskt förhållande utanför arbetsområdet (endast NAS).
- **P1171**: D2 workshop manual 2003 (VDR 100330 NAS 6): 'System too lean (bank 1) - additive injector adaptive fuelling - lean limit exceeded LH bank'. Matches LR's table. Other meanings in circulation ('rotor sensor fault' in a phone app, 'rich limit' in a 1999 P38A manual) don't apply to the D2. Typical cause: vacuum leak on the LH bank.  
  *Svenska:* D2-verkstadshandboken 2003 (VDR 100330 NAS 6): 'för magert (bank 1) – additiv adaptiv bränsleanpassning har nått magra gränsen, vänster bank'. Stämmer med LR:s tabell. Andra tolkningar som cirkulerar ('rotorgivarfel' i en mobilapp, 'fet gräns' i en P38A-manual från 1999) gäller inte D2. Vanlig orsak: vakuumläcka på vänster bank.
- **P1174**: D2 workshop manual 2003 (VDR 100330 NAS 6): 'System too lean (bank 2) - additive injector adaptive fuelling - lean limit exceeded RH bank'. Matches LR's table. The 'cam sensor fault' meaning from a phone app doesn't apply to the D2. Typical cause: vacuum leak on the RH bank.  
  *Svenska:* D2-verkstadshandboken 2003 (VDR 100330 NAS 6): 'för magert (bank 2) – additiv adaptiv bränsleanpassning har nått magra gränsen, höger bank'. Stämmer med LR:s tabell. Tolkningen 'kamaxelgivarfel' från en mobilapp gäller inte D2. Vanlig orsak: vakuumläcka på höger bank.
- **P1562**: RAVE: battery voltage below 9 V (the forum list only says 'battery supply check').  
  *Svenska:* RAVE: batterispänning under 9 V (forumlistan säger bara 'batterimatning, kontroll').

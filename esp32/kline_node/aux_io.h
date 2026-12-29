// aux_io.h — the car's own inputs on the node: reverse light and other on/off signals,
// steering-wheel buttons, and 12 V measuring channels for hunting intermittent faults
// (hardware/aux-inputs.md). Included once, from kline_node.ino, after usbHost() and bridgeMode.
//
// A FreeRTOS task on core 0 samples every input every AUX_PERIOD_MS, so the K-line reads and
// Influx posts that block loop() on core 1 never stretch the sampling. That matters for the
// measuring channels, whose job is to catch a feed that drops for ~200 ms.
//
// What leaves the task:
//  - edges (on/off inputs, button press/release) go to a queue. When the Pi is on USB they are
//    also written straight to the port, one line each, so a blocked loop() does not delay the
//    camera or a volume press.
//  - 1 s windows (min / max / mean per channel) go to a ring that loop() drains to Influx.
//
// USB lines, node → Pi (each one write() call, so it never splits; a leading '\n' ends any
// half-printed debug line first):
//   @I <name> <0|1>     on/off input level (rev, din2..din4). On every edge and every 5 s.
//   @K <button> <1|0>   steering-wheel button press (1) / release (0). <button> is vol_down,
//                       vol_up, seek_up, seek_down, mode, or ?<mV> for a level not in the table.
// Influx (via influxPost, so over USB when the Pi is there, else WiFi or the spill):
//   aux,vehicle=… aux1=12.31,aux1_min=…,aux1_max=…,ads01=…   (1 Hz, channels in the mask)
//   input,vehicle=…,name=rev state=1i                        (edges)
//   swc,vehicle=…,btn=vol_up state=1i,mv=497i                (edges)
#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <freertos/queue.h>

// ---- configuration ---------------------------------------------------------------------
static const uint32_t AUX_PERIOD_MS = 5;
static const uint32_t AUX_WINDOW_MS = 1000;
// Every 12 V measuring input has a 100k / 15k divider (×7.667): 16 V lands at 2.09 V.
static const float AUX_DIV = (100.0f + 15.0f) / 15.0f;

// On/off inputs through a PC817 opto board (e.g. HY-M154, 4 channels, output VCC = the node's
// 3.3 V). Those boards pull the output low when the input is live: active-low, internal pull-up.
// Flip DIN_ACTIVE_LOW if the board's jumper is set the other way. IN1 is the reverse light.
struct DinChan { const char *name; uint8_t pin; };
static const DinChan DIN_CH[] = { { "rev", 25 }, { "din2", 26 }, { "din3", 27 }, { "din4", 14 } };
static const int  DIN_N = sizeof DIN_CH / sizeof DIN_CH[0];
static const bool DIN_ACTIVE_LOW = true;
static const int  DIN_DEBOUNCE = 4;                    // samples (20 ms)

// Measuring channels. Kind 0 = ESP32 ADC1 pin (ADC2 is unusable while WiFi runs; ~30 mV at
// 12 V, noisy, fine for a feed that drops out). Kind 1 = ADS1115 single-ended (A0..A3, ±4.096 V
// range, ~1 mV at 12 V). Kind 2 = ADS1115 differential pair (±0.256 V range at the pins = ±1.96 V
// at the probes, ~0.06 mV): the voltage *between* two probes, for an earth offset or the drop
// over a connection. The ADS channels only exist if the board answers on I²C.
struct AuxChan { const char *name; uint8_t kind; uint8_t arg; };
static const AuxChan AUX_CH[] = {
  { "aux1", 0, 36 }, { "aux2", 0, 39 }, { "aux3", 0, 32 }, { "aux4", 0, 33 }, { "aux5", 0, 35 },
  { "ads0", 1, 4 }, { "ads1", 1, 5 }, { "ads2", 1, 6 }, { "ads3", 1, 7 },   // arg = ADS MUX
  { "ads01", 2, 0 }, { "ads23", 2, 3 },
};
static const int AUX_N = sizeof AUX_CH / sizeof AUX_CH[0];
static const uint8_t ADS_ADDR = 0x48;                  // ADDR pin to GND
static const int ADS_SDA = 21, ADS_SCL = 22;

// Steering wheel ladder (C0098 pins 2/3, SB/SR) with a pull-up to 3.3 V on the node:
// V = 3300 · R / (R_PULL + R). Forum values, not yet measured on this car; /data "swc_mv" shows
// the live level for calibrating. 2.2 kΩ keeps mode (2680 Ω) at 1.81 V, inside the linear range,
// with ≥ 0.38 V between neighbours.
static const uint8_t SWC_PIN   = 34;
static const float   SWC_PULL  = 2200.0f;
static const int     SWC_IDLE_MV = 2700;     // above this = no button (open ladder ≈ 3.3 V)
static const int     SWC_TOL_MV  = 150;      // further than this from every entry → "?<mV>"
static const int     SWC_DEBOUNCE = 4;       // samples (20 ms)
struct SwcBtn { const char *name; float ohm; };
static const SwcBtn SWC_BTN[] = {
  { "vol_down", 0 }, { "vol_up", 390 }, { "seek_up", 860 }, { "seek_down", 1680 }, { "mode", 2680 },
};
static const int SWC_N = sizeof SWC_BTN / sizeof SWC_BTN[0];

// ---- shared state ----------------------------------------------------------------------
struct AuxWin { uint32_t endMs; uint16_t n[AUX_N]; float mn[AUX_N], mx[AUX_N], mean[AUX_N]; };
static const int AUX_RING = 32;              // 32 s: rides out a long blocking reconnect
static AuxWin    auxRing[AUX_RING];
static volatile int auxHead = 0, auxTail = 0;   // head = next write, tail = next read
static volatile uint32_t auxDroppedWin = 0;
static portMUX_TYPE auxMux = portMUX_INITIALIZER_UNLOCKED;

struct AuxEvt { uint8_t kind; int8_t id; uint8_t state; uint16_t mv; uint32_t ms; };  // kind 1 = swc, 2 = din
static QueueHandle_t auxQ = nullptr;
static volatile uint32_t auxDroppedEvt = 0;

static volatile bool   auxOn = false;        // master switch (NVS "aux"): unwired pins float
static volatile uint16_t auxMask = 0;        // which channels go to Influx (NVS "auxmask")
static volatile float  auxNow[AUX_N];        // latest volts (NAN = no reading), for /data
static volatile bool   adsOk = false;
static volatile int    swcNowMv = 0;
static volatile int8_t swcCur = -1;          // pressed button, -1 none, -2 unknown level
static volatile uint16_t swcCurMv = 0;
static volatile uint8_t dinState = 0;        // bit per DIN_CH

// ---- ADS1115 (polled one conversion per tick, so it never blocks the 5 ms loop) --------
static bool adsWrite(uint8_t reg, uint16_t v) {
  Wire.beginTransmission(ADS_ADDR);
  Wire.write(reg); Wire.write(v >> 8); Wire.write(v & 0xFF);
  return Wire.endTransmission() == 0;
}
static bool adsRead(int16_t &out) {
  Wire.beginTransmission(ADS_ADDR);
  Wire.write(0x00);                                       // conversion register
  if (Wire.endTransmission() != 0 || Wire.requestFrom((int)ADS_ADDR, 2) != 2) return false;
  out = (int16_t)((Wire.read() << 8) | Wire.read());
  return true;
}
// Start a single-shot conversion: OS=1, MUX, PGA, single-shot, 860 SPS, comparator off.
static bool adsStart(uint8_t mux, bool fine) {
  uint16_t pga = fine ? 5 : 1;                            // 5 = ±0.256 V, 1 = ±4.096 V
  return adsWrite(0x01, (1u << 15) | ((uint16_t)mux << 12) | (pga << 9) | (1u << 8) | (7u << 5) | 3u);
}
static bool adsProbe() { Wire.beginTransmission(ADS_ADDR); return Wire.endTransmission() == 0; }

// ---- helpers ---------------------------------------------------------------------------
static int swcExpectMv(int i) { float r = SWC_BTN[i].ohm; return (int)(3300.0f * r / (SWC_PULL + r)); }
// Nearest table entry, or -2 when the level is a press but matches nothing.
static int8_t swcClassify(int mv) {
  if (mv > SWC_IDLE_MV) return -1;
  int best = -2, bestD = SWC_TOL_MV + 1;
  for (int i = 0; i < SWC_N; i++) { int d = abs(mv - swcExpectMv(i)); if (d < bestD) { bestD = d; best = i; } }
  return (int8_t)best;
}
static void auxUsbLine(const char *kind, const char *name, int state) {
  if (!auxOn || bridgeMode || !usbHost()) return;   // cable mode owns the port byte for byte
  char buf[48];
  int n = snprintf(buf, sizeof buf, "\n@%s %s %d\n", kind, name, state);
  Serial.write((const uint8_t *)buf, n);
}
static void swcName(int8_t id, uint16_t mv, char *out, size_t len) {
  if (id >= 0) snprintf(out, len, "%s", SWC_BTN[id].name);
  else snprintf(out, len, "?%u", (unsigned)mv);
}
static void auxEmit(uint8_t kind, int8_t id, uint8_t state, uint16_t mv) {
  AuxEvt e = { kind, id, state, mv, millis() };
  if (auxQ && xQueueSend(auxQ, &e, 0) != pdTRUE) auxDroppedEvt++;
  if (kind == 2) auxUsbLine("I", DIN_CH[id].name, state);
  else { char nm[16]; swcName(id, mv, nm, sizeof nm); auxUsbLine("K", nm, state); }
}

// ---- DS3231 real-time clock (optional, same I²C bus) ----------------------------------
// The node is fed from KL15 and boots with no clock; the Pi has no RTC either and only sends a
// real "@T" once chrony has synced (a minute or more, longer for a cold GPS fix). Until then
// every line waits in the flash spill, and a drive that ends before any clock arrives loses its
// engine lines. A DS3231 (0x68, beside the ADS1115 at 0x48) gives the node the time at power-on.
// It is read once in auxBegin, before the task starts, and written back from the task (the task
// owns the bus) whenever a TRUSTED time arrives: a "@T" step or an SNTP sync. The RTC's own time
// is never written back. Without the module nothing changes. Kept in UTC.
static const uint8_t RTC_ADDR = 0x68;
static volatile bool rtcOk = false;            // module answered
static volatile bool rtcSetClock = false;      // the clock came from the RTC at this boot
static volatile bool rtcSyncPending = false;   // set by loop() on a trusted time; done by the task
static volatile uint32_t rtcWrites = 0;
static uint8_t bcd2bin(uint8_t v) { return (v >> 4) * 10 + (v & 0x0F); }
static uint8_t bin2bcd(int v) { return (uint8_t)(((v / 10) << 4) | (v % 10)); }
// Days since 1970-01-01 for a civil date (Howard Hinnant's algorithm), UTC, no time zone involved.
static long daysFromCivil(int y, unsigned m, unsigned d) {
  y -= m <= 2;
  const long era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = (unsigned)(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + (long)doe - 719468;
}
// Epoch from the RTC, or 0 if it is missing or its oscillator stopped (OSF: battery lost).
static long rtcRead() {
  Wire.beginTransmission(RTC_ADDR); Wire.write(0x0F);
  if (Wire.endTransmission() != 0 || Wire.requestFrom((int)RTC_ADDR, 1) != 1) return 0;
  rtcOk = true;
  if (Wire.read() & 0x80) return 0;                         // OSF: time not valid
  Wire.beginTransmission(RTC_ADDR); Wire.write(0x00);
  if (Wire.endTransmission() != 0 || Wire.requestFrom((int)RTC_ADDR, 7) != 7) return 0;
  uint8_t r[7]; for (int i = 0; i < 7; i++) r[i] = Wire.read();
  int sec = bcd2bin(r[0] & 0x7F), min = bcd2bin(r[1] & 0x7F), hr = bcd2bin(r[2] & 0x3F);
  int day = bcd2bin(r[4] & 0x3F), mon = bcd2bin(r[5] & 0x1F), yr = 2000 + bcd2bin(r[6]);
  if (mon < 1 || mon > 12 || day < 1 || day > 31 || hr > 23) return 0;
  return daysFromCivil(yr, mon, day) * 86400L + hr * 3600L + min * 60L + sec;
}
static bool rtcWrite(long ep) {
  time_t t = (time_t)ep; struct tm tm; gmtime_r(&t, &tm);
  Wire.beginTransmission(RTC_ADDR); Wire.write(0x00);
  Wire.write(bin2bcd(tm.tm_sec)); Wire.write(bin2bcd(tm.tm_min)); Wire.write(bin2bcd(tm.tm_hour));
  Wire.write(bin2bcd(tm.tm_wday + 1)); Wire.write(bin2bcd(tm.tm_mday));
  Wire.write(bin2bcd(tm.tm_mon + 1)); Wire.write(bin2bcd(tm.tm_year % 100));
  if (Wire.endTransmission() != 0) return false;
  Wire.beginTransmission(RTC_ADDR); Wire.write(0x0F); Wire.write(0x00);   // clear OSF
  return Wire.endTransmission() == 0;
}
static void rtcTrustedTime() { rtcSyncPending = true; }
// At boot, before the task: set the system clock from the RTC if nothing better is there yet.
static void rtcBoot() {
  long ep = rtcRead();
  if (ep > 1700000000 && time(nullptr) < 1700000000) {
    struct timeval tv = { (time_t)ep, 0 };
    settimeofday(&tv, nullptr);
    rtcSetClock = true;
  }
  Serial.printf("RTC: %s%s\n", rtcOk ? "DS3231 found" : "none",
                rtcSetClock ? ", clock set from it" : (rtcOk ? ", time not valid yet" : ""));
}

// ---- the sampling task (core 0) --------------------------------------------------------
static void auxTask(void *) {
  float mn[AUX_N], mx[AUX_N], sum[AUX_N]; uint16_t cnt[AUX_N];
  auto resetWin = [&]() { for (int c = 0; c < AUX_N; c++) { mn[c] = 1e9; mx[c] = -1e9; sum[c] = 0; cnt[c] = 0; } };
  auto add = [&](int c, float v) {
    auxNow[c] = v;
    if (v < mn[c]) mn[c] = v;
    if (v > mx[c]) mx[c] = v;
    sum[c] += v; cnt[c]++;
  };
  resetWin();
  for (int c = 0; c < AUX_N; c++) auxNow[c] = NAN;
  uint32_t winStart = millis(), lastRefresh = 0, lastProbe = 0;
  int dinRun[DIN_N] = {0}; int8_t swcCand = -1; int swcRun = 0; uint16_t swcCandMv = 0;
  int adsCh = -1;                                          // channel whose conversion is running
  TickType_t wake = xTaskGetTickCount();
  for (;;) {
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(AUX_PERIOD_MS));
    if (rtcSyncPending) {                                  // a trusted time arrived: store it
      rtcSyncPending = false;
      time_t t = time(nullptr);
      if (t > 1700000000 && rtcWrite((long)t)) { rtcOk = true; rtcWrites++; }
    }
    if (!auxOn) { resetWin(); winStart = millis(); swcCur = -1; dinState = 0; adsCh = -1; continue; }
    uint32_t now = millis();
    // ESP32 ADC channels: every tick.
    for (int c = 0; c < AUX_N; c++)
      if (AUX_CH[c].kind == 0) add(c, analogReadMilliVolts(AUX_CH[c].arg) * AUX_DIV / 1000.0f);
    // ADS1115: collect the conversion started last tick (done after 1.2 ms), start the next.
    // Six channels → each is sampled every 30 ms, enough to see a 200 ms drop.
    if (!adsOk && now - lastProbe > 2000) { lastProbe = now; adsOk = adsProbe(); adsCh = -1; }
    if (adsOk) {
      int16_t raw;
      if (adsCh >= 0) {
        if (!adsRead(raw)) { adsOk = false; adsCh = -1; }
        else {
          bool fine = AUX_CH[adsCh].kind == 2;
          float pin = raw * (fine ? 0.256f : 4.096f) / 32768.0f;
          add(adsCh, pin * AUX_DIV);
        }
      }
      if (adsOk) {
        int next = adsCh;
        do { next = (next + 1) % AUX_N; } while (AUX_CH[next].kind == 0);
        if (adsStart(AUX_CH[next].arg, AUX_CH[next].kind == 2)) adsCh = next;
        else { adsOk = false; adsCh = -1; }
      }
      if (!adsOk) for (int c = 0; c < AUX_N; c++) if (AUX_CH[c].kind) auxNow[c] = NAN;
    }
    // On/off inputs.
    for (int d = 0; d < DIN_N; d++) {
      bool on = (digitalRead(DIN_CH[d].pin) == LOW) == DIN_ACTIVE_LOW;
      bool was = dinState & (1 << d);
      if (on != was) { if (++dinRun[d] >= DIN_DEBOUNCE) { dinRun[d] = 0; dinState ^= (1 << d); auxEmit(2, d, on, 0); } }
      else dinRun[d] = 0;
    }
    // Steering wheel: a level must hold SWC_DEBOUNCE samples before it counts.
    int mv = analogReadMilliVolts(SWC_PIN);
    swcNowMv = mv;
    int8_t k = swcClassify(mv);
    if (k == swcCand && (k != -2 || abs(mv - swcCandMv) < SWC_TOL_MV)) swcRun++;
    else { swcCand = k; swcCandMv = mv; swcRun = 1; }
    if (swcRun == SWC_DEBOUNCE && k != swcCur) {
      if (swcCur != -1) auxEmit(1, swcCur, 0, swcCurMv);            // release the old one first
      swcCur = k; swcCurMv = mv;
      if (k != -1) auxEmit(1, k, 1, mv);
    }
    if (now - lastRefresh >= 5000) {                                 // level refresh for the Pi
      lastRefresh = now;
      for (int d = 0; d < DIN_N; d++) auxUsbLine("I", DIN_CH[d].name, (dinState >> d) & 1);
    }
    if (now - winStart >= AUX_WINDOW_MS) {
      portENTER_CRITICAL(&auxMux);
      AuxWin &w = auxRing[auxHead];
      w.endMs = now;
      for (int c = 0; c < AUX_N; c++) {
        w.n[c] = cnt[c]; w.mn[c] = mn[c]; w.mx[c] = mx[c]; w.mean[c] = cnt[c] ? sum[c] / cnt[c] : 0;
      }
      auxHead = (auxHead + 1) % AUX_RING;
      if (auxHead == auxTail) { auxTail = (auxTail + 1) % AUX_RING; auxDroppedWin++; }   // overwrite oldest
      portEXIT_CRITICAL(&auxMux);
      resetWin(); winStart = now;
    }
  }
}

static void auxBegin() {
  for (int c = 0; c < AUX_N; c++) if (AUX_CH[c].kind == 0) analogSetPinAttenuation(AUX_CH[c].arg, ADC_11db);
  analogSetPinAttenuation(SWC_PIN, ADC_11db);
  for (int d = 0; d < DIN_N; d++) pinMode(DIN_CH[d].pin, INPUT_PULLUP);
  Wire.begin(ADS_SDA, ADS_SCL, 400000);      // used only by auxTask from here on
  Wire.setTimeOut(5);                        // a missing/hung board must not stall the task
  rtcBoot();                                 // before the task: it owns the bus afterwards
  auxQ = xQueueCreate(32, sizeof(AuxEvt));
  xTaskCreatePinnedToCore(auxTask, "aux", 4096, nullptr, 2, nullptr, 0);
}

// ---- loop() side: drain to Influx lines ------------------------------------------------
// Appends Influx lines for everything pending to `body`, each passed through
// `stamp(line, ms)`. Returns how many lines were produced. `vehicle` is the tag value.
template <typename Stamp>
static int auxDrain(String &body, const char *vehicle, Stamp stamp) {
  int lines = 0;
  AuxEvt e;
  while (auxQ && xQueueReceive(auxQ, &e, 0) == pdTRUE) {
    String l;
    if (e.kind == 2) l = String("input,vehicle=") + vehicle + ",name=" + DIN_CH[e.id].name +
                         " state=" + String(e.state) + "i";
    else { char nm[16]; swcName(e.id, e.mv, nm, sizeof nm);
           l = String("swc,vehicle=") + vehicle + ",btn=" + nm + " state=" + String(e.state) +
               "i,mv=" + String(e.mv) + "i"; }
    body += stamp(l, e.ms); lines++;
  }
  for (;;) {
    AuxWin w;
    portENTER_CRITICAL(&auxMux);
    bool have = auxTail != auxHead;
    if (have) { w = auxRing[auxTail]; auxTail = (auxTail + 1) % AUX_RING; }
    portEXIT_CRITICAL(&auxMux);
    if (!have) break;
    String l = String("aux,vehicle=") + vehicle + " ";
    bool first = true;
    for (int c = 0; c < AUX_N; c++) {
      if (!(auxMask & (1u << c)) || !w.n[c]) continue;   // off, or no reading (ADS missing)
      if (!first) l += ',';
      first = false;
      int dp = AUX_CH[c].kind == 0 ? 2 : 4;
      l += String(AUX_CH[c].name) + "=" + String(w.mean[c], dp) +
           "," + AUX_CH[c].name + "_min=" + String(w.mn[c], dp) +
           "," + AUX_CH[c].name + "_max=" + String(w.mx[c], dp);
    }
    if (first) continue;                     // nothing to log in this window
    body += stamp(l, w.endMs); lines++;
  }
  return lines;
}

// JSON fragment for /data (no leading comma). Channel order = AUX_CH; null = no reading.
static String auxJson() {
  String j = String("\"aux\":{\"on\":") + (auxOn ? 1 : 0) + ",\"mask\":" + (int)auxMask +
             ",\"ads\":" + (adsOk ? 1 : 0) + ",\"names\":[";
  for (int c = 0; c < AUX_N; c++) { if (c) j += ','; j += '"'; j += AUX_CH[c].name; j += '"'; }
  j += "],\"v\":[";
  for (int c = 0; c < AUX_N; c++) {
    if (c) j += ',';
    float v = auxNow[c];
    j += isnan(v) ? String("null") : String(v, AUX_CH[c].kind == 0 ? 2 : 4);
  }
  char nm[16]; swcName(swcCur, swcCurMv, nm, sizeof nm);
  j += String("],\"din\":") + (int)dinState + ",\"rev\":" + (dinState & 1) + ",\"swc_mv\":" + (int)swcNowMv +
       ",\"swc\":\"" + (swcCur == -1 ? "" : nm) + "\",\"drop_win\":" + (unsigned long)auxDroppedWin +
       ",\"drop_evt\":" + (unsigned long)auxDroppedEvt + "}";
  return j;
}

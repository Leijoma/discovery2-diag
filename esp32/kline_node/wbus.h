// wbus.h — read-only Webasto W-Bus for the fuel-burning heater (Thermo Top Z), test T-28.
//
// The heater's diagnostic wire is OBD pin 13, not the K-line on pin 7 (references/webasto_fbh.md).
// For a first test the node's L9637D is moved from pin 7 to pin 13 on the board, and "FBH mode"
// (/fbh?mode=1, persisted) turns the node into a W-Bus reader: no Td5/SLABS traffic at all, the
// same UART2 at 2400 baud 8E1, woken with a 50 ms break. Mirrors tools/wbus_probe.py, including
// its guard: only identification (51), status (50), static data (53), the error LIST/DETAIL
// (56 01/02) and the CO2 read (57 01) can be sent. Heater on/off, ventilation, boost, keep-alive
// (44), component tests (45), error erase (56 03) and CO2 write (57 03) are refused in code.
//
// Frame: F4 <len> <cmd> <data…> <xor>; len counts cmd + data + checksum. Reply 4F … <cmd|0x80>,
// NAK cmd 7F. Source: the 2011 W-Bus notes (libwbus / github.com/H4jen/webasto), kandidat.
//
// Included from kline_node.ino after influxPost/spillLine/uniqueTs/epochNow are defined.

// fbhMode (persisted "fbh") is declared in kline_node.ino: the heartbeat reports it.
static bool     fbhOpen   = false;      // UART2 currently at 2400 8E1
static uint32_t fbhLastStatus = 0, fbhLastFull = 0;
static String   fbhReport;              // last full read, for /fbh
static int      wbusGot = 0, wbusEcho = 0;   // last request: bytes heard, own frame echoed (0/1)
static const uint32_t FBH_STATUS_MS = 30000;       // status (50 03/05/07) every 30 s
static const uint32_t FBH_FULL_MS   = 600000;      // identity + hours + errors every 10 min

static bool wbusAllowed(uint8_t cmd, const uint8_t *d, uint8_t n) {
  if (cmd == 0x50 || cmd == 0x51 || cmd == 0x53) return true;
  if (cmd == 0x56 && n >= 1 && (d[0] == 0x01 || d[0] == 0x02)) return true;
  if (cmd == 0x57 && n >= 1 && d[0] == 0x01) return true;
  return false;                                     // everything that acts or erases
}

static void wbusOpen() {
  Serial2.end();
  serial2Up = false;                                // ensureSerial() re-begins K-line settings later
  pinMode(PIN_KTX, OUTPUT);
  digitalWrite(PIN_KTX, KLINE_INVERT ? HIGH : LOW); delay(50);   // 50 ms break (wake-up)
  digitalWrite(PIN_KTX, KLINE_INVERT ? LOW : HIGH); delay(50);
  Serial2.begin(2400, SERIAL_8E1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  while (Serial2.available()) Serial2.read();
  fbhOpen = true;
}
static void wbusClose() {
  if (!fbhOpen) return;
  Serial2.end();
  fbhOpen = false;
  serial2Up = false;
}

// One request. Returns 1 ack (payload in out/outN, starting with the echoed index), 0 none,
// -1 NAK, -2 bad checksum, -3 refused. `raw` gets the reply bytes as hex for the log.
static int wbusAsk(uint8_t cmd, const uint8_t *d, uint8_t n, uint8_t *out, uint8_t &outN, String &raw) {
  outN = 0; raw = "";
  if (!wbusAllowed(cmd, d, n) || n > 8) return -3;
  uint8_t fr[12]; uint8_t len = 0;
  fr[len++] = 0xF4; fr[len++] = n + 2; fr[len++] = cmd;
  for (uint8_t i = 0; i < n; i++) fr[len++] = d[i];
  uint8_t x = 0; for (uint8_t i = 0; i < len; i++) x ^= fr[i];
  fr[len++] = x;
  while (Serial2.available()) Serial2.read();
  Serial2.write(fr, len); Serial2.flush();
  uint8_t rx[80]; size_t got = 0;
  uint32_t t0 = millis(), last = millis();
  while (millis() - t0 < 1500 && got < sizeof rx) {
    if (Serial2.available()) { rx[got++] = (uint8_t)Serial2.read(); last = millis(); }
    else if (got > len && millis() - last > 150) break;
    else delay(1);
  }
  size_t from = 0;                                  // skip our own echo
  if (got >= len && memcmp(rx, fr, len) == 0) from = len;
  wbusGot = (int)got; wbusEcho = from ? 1 : 0;      // no echo at all = the TX never reached the wire
  raw = toHex(rx + from, got - from);
  for (size_t i = from; i + 2 < got; i++) {
    if (rx[i] != 0x4F) continue;
    uint8_t L = rx[i + 1];
    if (L < 2 || i + 2 + L > got) continue;
    uint8_t c = 0; for (size_t k = i; k < i + 1 + L; k++) c ^= rx[k];
    if (c != rx[i + 1 + L]) return -2;
    if (rx[i + 2] == 0x7F) return -1;
    if (rx[i + 2] != (cmd | 0x80)) continue;
    outN = (uint8_t)min((int)L - 2, 64);            // after the command byte, before the checksum
    memcpy(out, rx + i + 3, outN);
    return 1;
  }
  return 0;
}

static uint16_t be16(const uint8_t *p) { return (uint16_t)(p[0] << 8 | p[1]); }

// Read and log. `full`: identity + hours + error memory too. Returns the number of acks.
// Each read wakes the bus and opens UART2 at 2400 8E1, and closes it again at the end, so no
// other code path (mute, cable mode, a K-line helper) can leave it at the wrong speed.
static int fbhRead(bool full) {
  wbusOpen();
  uint32_t atMs = millis();
  String line = String("fbh,vehicle=") + LOG_VEHICLE + " ";
  String rep, rawAll; int acks = 0, asked = 0;
  uint8_t out[64], n; String raw;
  auto ask = [&](uint8_t cmd, uint8_t idx, uint8_t extra, bool hasExtra) -> int {
    uint8_t d[2] = { idx, extra };
    int r = wbusAsk(cmd, d, hasExtra ? 2 : 1, out, n, raw);
    asked++; if (r == 1) acks++;
    char tag[12]; snprintf(tag, sizeof tag, "%02X%02X", cmd, idx);
    rawAll += tag; rawAll += ':'; rawAll += (r == 1 ? raw : String(r)); rawAll += ';';
    rep += String(tag) + " " + (r == 1 ? "ack " : r == 0 ? "none " : r == -1 ? "nak " : "err ") + raw +
           " (heard " + String(wbusGot) + " B, echo " + String(wbusEcho) + ")\n";
    return r;
  };
  if (full) {
    if (ask(0x51, 0x0A, 0, false) == 1 && n >= 2) line += "wbus_ver=" + String(out[1] >> 4) + "." + String(out[1] & 15) + ",";
    if (ask(0x51, 0x0B, 0, false) == 1 && n >= 2) {
      String nm; for (int i = 1; i < n; i++) if (out[i] >= 32 && out[i] < 127 && out[i] != '"') nm += (char)out[i];
      nm.trim(); line += "name=\"" + nm + "\",";
    }
    ask(0x51, 0x0C, 0, false); ask(0x51, 0x01, 0, false); ask(0x51, 0x02, 0, false);
    ask(0x51, 0x04, 0, false); ask(0x51, 0x05, 0, false); ask(0x51, 0x09, 0, false);
    if (ask(0x50, 0x06, 0, false) == 1 && n >= 9) {
      line += "work_h=" + String(be16(out + 1)) + "i,oper_h=" + String(be16(out + 4)) +
              "i,starts=" + String(be16(out + 7)) + "i,";
    }
    ask(0x50, 0x12, 0, false);
    if (ask(0x56, 0x01, 0, false) == 1 && n >= 2) {
      int cnt = out[1]; String errs; uint8_t codes[16]; int nc = 0;
      for (int k = 0; k < cnt && 3 + 2 * k < n && nc < 16; k++) {
        codes[nc++] = out[2 + 2 * k];
        char e[12]; snprintf(e, sizeof e, "%s%02X:%d", errs.length() ? "," : "", out[2 + 2 * k], out[3 + 2 * k] + 1);
        errs += e;
      }
      line += "nerr=" + String(cnt) + "i,errs=\"" + errs + "\",";
      for (int k = 0; k < nc; k++) ask(0x56, 0x02, codes[k], true);
    }
  }
  if (ask(0x50, 0x03, 0, false) == 1 && n >= 2) line += "onbits=" + String(out[1]) + "i,";
  if (ask(0x50, 0x05, 0, false) == 1 && n >= 9) {
    line += "temp=" + String((int)out[1] - 50) + "i,volt=" + String(be16(out + 2) / 1000.0, 2) +
            ",flame=" + String(out[4]) + "i,power=" + String(be16(out + 5)) + "i,";
  }
  if (ask(0x50, 0x07, 0, false) == 1 && n >= 2) line += "state=" + String(out[1]) + "i,";
  line += "acks=" + String(acks) + "i,asked=" + String(asked) + "i,raw=\"" + rawAll + "\"";
  long ts = uniqueTs(line, epochNow());
  if (ts) { line += " "; line += String(ts); influxPost(line) == 204 || spillLine(line, atMs); }
  else spillLine(line, atMs);
  wbusClose();
  if (full) fbhReport = rep;
  Serial.printf("FBH: %d/%d answered\n", acks, asked);
  return acks;
}

// /fbh?ds2=1|0    → BMW DS2 IDENT test + background address sweep / its progress
// /fbh?kwp=1      → read-only KWP2000 session with the heater at 0x51 (FBH mode only)
// /fbh?probe=1 — one-off protocol sweep for when the line is live but 0/N answer (T-28,
// 2026-12-03: 12 V on pin 13, echo fine, no reply). Read only: W-Bus 51 0A/0B and a KWP2000
// StartCommunication (81) are the only frames sent. Returns a text report.
static String fbhListen(uint32_t ms) {
  uint8_t rx[64]; size_t got = 0; uint32_t t0 = millis(); size_t total = 0;
  while (millis() - t0 < ms) {
    if (Serial2.available()) { uint8_t b = Serial2.read(); total++; if (got < sizeof rx) rx[got++] = b; }
    else delay(1);
  }
  return String(total) + " B " + toHex(rx, got);
}
static void fbhBreak(uint16_t lowMs, uint16_t highMs) {
  Serial2.end();
  pinMode(PIN_KTX, OUTPUT);
  if (lowMs) { digitalWrite(PIN_KTX, KLINE_INVERT ? HIGH : LOW); delay(lowMs); }
  digitalWrite(PIN_KTX, KLINE_INVERT ? LOW : HIGH); delay(highMs);
}
static String fbhProbe() {
  String rep;
  // 1. passive: does anything talk on pin 13 by itself?
  Serial2.end(); Serial2.begin(2400, SERIAL_8E1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  rep += "listen 2400 8E1 3 s: " + fbhListen(3000) + "\n";
  Serial2.end(); Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  rep += "listen 10400 8N1 3 s: " + fbhListen(3000) + "\n";
  // 2. W-Bus with different wake-ups, speeds and formats
  struct V { const char *name; uint32_t baud; uint32_t cfg; uint16_t lo, hi; };
  const V vs[] = { {"2400 8E1 break50", 2400, SERIAL_8E1, 50, 50},
                   {"2400 8E1 break200", 2400, SERIAL_8E1, 200, 100},
                   {"2400 8E1 break25", 2400, SERIAL_8E1, 25, 25},
                   {"2400 8E1 nobreak", 2400, SERIAL_8E1, 0, 50},
                   {"2400 8N1 break50", 2400, SERIAL_8N1, 50, 50},
                   {"9600 8E1 break50", 9600, SERIAL_8E1, 50, 50},
                   {"10400 8E1 break50", 10400, SERIAL_8E1, 50, 50} };
  uint8_t out[64], n; String raw;
  for (const V &v : vs) {
    fbhBreak(v.lo, v.hi);
    Serial2.begin(v.baud, v.cfg, PIN_KRX, PIN_KTX, KLINE_INVERT);
    while (Serial2.available()) Serial2.read();
    for (uint8_t idx : {(uint8_t)0x0A, (uint8_t)0x0B, (uint8_t)0x0A}) {
      int r = wbusAsk(0x51, &idx, 1, out, n, raw);
      char t[8]; snprintf(t, sizeof t, "51%02X", idx);
      rep += String(v.name) + " " + t + ": " + String(r) + " heard " + wbusGot + " echo " + wbusEcho +
             " " + raw + "\n";
      delay(100);
    }
  }
  // 3. KWP2000 fast init + StartCommunication, functional (33) and a few physical guesses
  for (uint8_t tgt : {(uint8_t)0x33, (uint8_t)0x51, (uint8_t)0x52, (uint8_t)0x58, (uint8_t)0x10}) {
    Serial2.end(); delay(300);                        // W5 idle before a fast init
    fbhBreak(25, 25);
    Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
    while (Serial2.available()) Serial2.read();
    uint8_t f[5] = { (uint8_t)(tgt == 0x33 ? 0xC1 : 0x81), tgt, 0xF1, 0x81, 0 };
    for (int i = 0; i < 4; i++) f[4] += f[i];
    Serial2.write(f, 5); Serial2.flush();
    char t[24]; snprintf(t, sizeof t, "KWP 81 to %02X: ", tgt);
    rep += String(t) + fbhListen(400) + " (first 5 = echo)\n";
  }
  wbusClose(); Serial2.end(); fbhOpen = false; serial2Up = false;
  return rep;
}

// /fbh?kwp=1 — the heater answers KWP2000 on pin 13, not W-Bus (found 2026-12-03: fast init +
// 81 to address 0x51 → 83 F1 51 C1 C2 46 8E). Read-only session: only StartCommunication (81),
// startDiagnosticSession (10, default session 81 only), readEcuIdentification (1A), readDTCByStatus (18), readStatusOfDTC (17), readDataByLocalId (21),
// testerPresent (3E) and StopCommunication (82) can be sent. Addressed frames (8n 51 F1 …).
static const uint8_t FBH_KWP = 0x51;
static bool fbhKwpLenByte = true;
static bool fbhKwpAllowed(uint8_t sid) {
  return sid == 0x50 || sid == 0x51 || sid == 0x56 || sid == 0x10 || sid == 0x27 || sid == 0x22 || sid == 0x23 || sid == 0x12 || sid == 0x13 || sid == 0x81 || sid == 0x1A || sid == 0x18 || sid == 0x17 || sid == 0x21 || sid == 0x3E || sid == 0x82;
}
// Send one addressed request, return the reply bytes after our echo as hex ("" = silence).
static String fbhKwpAsk(const uint8_t *req, uint8_t n, int &kind) {
  kind = 0;
  if (n == 0 || n > 8 || !fbhKwpAllowed(req[0])) { kind = -3; return "refused"; }
  uint8_t f[16]; uint8_t L = 0;
  // Keybyte C2 (AL1=1, AL0=0): the length goes in its own byte after the addresses, not in the
  // format byte. StartCommunication itself is always sent the short way.
  bool lenByte = fbhKwpLenByte && req[0] != 0x81;
  f[L++] = lenByte ? 0x80 : (0x80 | n); f[L++] = FBH_KWP; f[L++] = 0xF1;
  if (lenByte) f[L++] = n;
  for (uint8_t i = 0; i < n; i++) f[L++] = req[i];
  uint8_t cs = 0; for (uint8_t i = 0; i < L; i++) cs += f[i];
  f[L++] = cs;
  while (Serial2.available()) Serial2.read();
  Serial2.write(f, L); Serial2.flush();
  uint8_t rx[160]; size_t got = 0; uint32_t t0 = millis(), last = millis();
  while (millis() - t0 < 1500 && got < sizeof rx) {
    if (Serial2.available()) { rx[got++] = Serial2.read(); last = millis(); }
    else if (got > L && millis() - last > 60) break;
    else delay(1);
  }
  size_t from = (got >= L && memcmp(rx, f, L) == 0) ? L : 0;
  size_t sid = from + 3;                            // reply SID: after 8n/80 T S (and a length byte)
  if (got > from && rx[from] == 0x80) sid++;
  if (got > sid) kind = (rx[sid] == (req[0] | 0x40)) ? 1 : (rx[sid] == 0x7F ? -1 : 2);
  return toHex(rx + from, got - from);
}
static String fbhKwp() {
  String rep; int k;
  fbhBreak(0, 300);                                   // W5 idle
  fbhBreak(25, 25);
  Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  const uint8_t sc[] = {0x81};
  String r = fbhKwpAsk(sc, 1, k);
  rep += "81 StartComm: " + r + "\n";
  if (k != 1) { Serial2.end(); serial2Up = false; return rep + "no session\n"; }
  const uint8_t reqs[][4] = {
    {2, 0x1A, 0x80}, {2, 0x1A, 0x86}, {2, 0x1A, 0x87}, {2, 0x1A, 0x8A}, {2, 0x1A, 0x90},
    {2, 0x1A, 0x91}, {2, 0x1A, 0x92}, {2, 0x1A, 0x97}, {2, 0x1A, 0x9B},
    {3, 0x18, 0x02, 0xFF}, {3, 0x18, 0x00, 0xFF}, {3, 0x17, 0xFF, 0x00},
    {2, 0x21, 0x01}, {2, 0x21, 0x02}, {2, 0x21, 0x03}, {2, 0x21, 0x04}, {2, 0x21, 0x05},
    {2, 0x21, 0x06}, {2, 0x21, 0x07}, {2, 0x21, 0x08}, {2, 0x21, 0x10}, {2, 0x21, 0x20},
    {2, 0x21, 0x30}, {2, 0x21, 0x40}, {2, 0x21, 0x50}, {2, 0x21, 0x60} };
  for (auto &q : reqs) {
    uint8_t n = q[0]; uint8_t b[4] = { q[1], q[2], q[3], 0x00 };
    if (b[0] == 0x18) { n = 4; b[3] = 0x00; }        // 18 <mode> <group hi> <group lo>
    r = fbhKwpAsk(b, n, k);
    char t[16]; snprintf(t, sizeof t, "%02X %02X%s: ", b[0], b[1], n > 2 ? " .." : "");
    rep += String(t) + (k == 1 ? "ack " : k == -1 ? "nrc " : k == 0 ? "none " : "? ") + r + "\n";
    delay(60);
  }
  const uint8_t stop[] = {0x82};
  rep += "82 StopComm: " + fbhKwpAsk(stop, 1, k) + "\n";
  Serial2.end(); serial2Up = false;
  return rep;
}

// /fbh?kwp=3 — sweep: 21 00..FF and 1A 80..9F, without and then with 10 81. Only replies that
// are not NRC 12 are listed, plus a count, so the report stays short.
static String fbhKwpSweep() {
  String rep; int k; fbhKwpLenByte = false;
  for (int pass = 0; pass < 2; pass++) {
    fbhBreak(0, 300); fbhBreak(25, 25);
    Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
    const uint8_t sc[] = {0x81};
    String r = fbhKwpAsk(sc, 1, k);
    rep += String("pass ") + pass + " 81: " + r + "\n";
    if (k != 1) continue;
    if (pass == 1) { const uint8_t ds[] = {0x10, 0x81}; rep += "10 81: " + fbhKwpAsk(ds, 2, k) + "\n"; }
    int n12 = 0, nNone = 0;
    for (int sid = 0; sid < 2; sid++) {
      int lo = sid ? 0x80 : 0x00, hi = sid ? 0x9F : 0xFF;
      for (int id = lo; id <= hi; id++) {
        uint8_t b[2] = { (uint8_t)(sid ? 0x1A : 0x21), (uint8_t)id };
        r = fbhKwpAsk(b, 2, k);
        if (k == 0) { nNone++; if (nNone > 3) break; continue; }   // link lost
        if (r.indexOf(" 7F ") >= 0 && r.indexOf(" 12 ") >= 0) { n12++; continue; }
        char t[12]; snprintf(t, sizeof t, "%02X %02X: ", b[0], b[1]);
        rep += String(t) + r + "\n";
        if (id % 16 == 0) { const uint8_t tp[] = {0x3E}; fbhKwpAsk(tp, 1, k); }
      }
    }
    rep += String("nrc12 ") + n12 + ", none " + nNone + "\n";
    const uint8_t stop[] = {0x82};
    rep += "82: " + fbhKwpAsk(stop, 1, k) + "\n";
    Serial2.end(); delay(500);
  }
  serial2Up = false;
  return rep;
}

// /fbh?kwp=4 — header-format variants on three harmless requests (10 81, 1A 80, 21 01), plus the
// same SIDs with no parameter. Built here from fixed tables: the SID is always one of the allowed
// read services, whatever header surrounds it.
static String fbhSendRaw(const uint8_t *f, uint8_t L) {
  while (Serial2.available()) Serial2.read();
  Serial2.write(f, L); Serial2.flush();
  uint8_t rx[64]; size_t got = 0; uint32_t t0 = millis(), last = millis();
  while (millis() - t0 < 800 && got < sizeof rx) {
    if (Serial2.available()) { rx[got++] = Serial2.read(); last = millis(); }
    else if (got > L && millis() - last > 60) break;
    else delay(1);
  }
  size_t from = (got >= L && memcmp(rx, f, L) == 0) ? L : 0;
  return toHex(rx + from, got - from);
}
static String fbhKwpVariants() {
  String rep; int k; fbhKwpLenByte = false;
  fbhBreak(0, 300); fbhBreak(25, 25);
  Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  const uint8_t sc[] = {0x81};
  rep += "81: " + fbhKwpAsk(sc, 1, k) + "\n";
  if (k != 1) { Serial2.end(); serial2Up = false; return rep; }
  const uint8_t reqs[][3] = { {2, 0x10, 0x81}, {2, 0x1A, 0x80}, {2, 0x21, 0x01},
                              {1, 0x1A, 0}, {1, 0x21, 0}, {1, 0x18, 0}, {1, 0x3E, 0} };
  const char *names[] = { "8n T S", "0n", "00 n", "Cn T S", "8(n+1) T S", "8n T F0", "8n T 13" };
  for (auto &q : reqs) {
    uint8_t n = q[0];
    for (int v = 0; v < 7; v++) {
      uint8_t f[12]; uint8_t L = 0;
      switch (v) {
        case 0: f[L++] = 0x80 | n; f[L++] = FBH_KWP; f[L++] = 0xF1; break;
        case 1: f[L++] = n; break;
        case 2: f[L++] = 0x00; f[L++] = n; break;
        case 3: f[L++] = 0xC0 | n; f[L++] = FBH_KWP; f[L++] = 0xF1; break;
        case 4: f[L++] = 0x80 | (n + 1); f[L++] = FBH_KWP; f[L++] = 0xF1; break;
        case 5: f[L++] = 0x80 | n; f[L++] = FBH_KWP; f[L++] = 0xF0; break;
        case 6: f[L++] = 0x80 | n; f[L++] = FBH_KWP; f[L++] = 0x13; break;
      }
      for (uint8_t i = 0; i < n; i++) f[L++] = q[1 + i];
      uint8_t cs = 0; for (uint8_t i = 0; i < L; i++) cs += f[i];
      f[L++] = cs;
      char t[40]; snprintf(t, sizeof t, "%02X%s [%s]: ", q[1], n > 1 ? (String(" ") + String(q[2], HEX)).c_str() : "", names[v]);
      rep += String(t) + fbhSendRaw(f, L) + "\n";
      delay(80);
      const uint8_t tp[] = {0x3E}; fbhKwpAsk(tp, 1, k); delay(60);   // keep the link up
    }
  }
  const uint8_t stop[] = {0x82};
  rep += "82: " + fbhKwpAsk(stop, 1, k) + "\n";
  Serial2.end(); serial2Up = false;
  return rep;
}

// /fbh?kwp=5 — parameter variants on read-only services. 10 never 85 (programming); 27 only odd
// sub-functions (request seed, never send key). Reconnects if a request kills the link.
static String fbhKwpParams() {
  String rep; int k; fbhKwpLenByte = false;
  static const uint8_t R[][5] = {   // {n, bytes…}
    {2,0x3E,0x01}, {2,0x3E,0x02}, {2,0x3E,0x00},
    {2,0x27,0x01}, {2,0x27,0x03}, {2,0x27,0x05}, {2,0x27,0x11}, {2,0x27,0x7D},
    {2,0x10,0x89}, {2,0x10,0x90}, {2,0x10,0x92}, {2,0x10,0x86}, {2,0x10,0xC0}, {3,0x10,0x81,0x0A},
    {3,0x1A,0x80,0x00}, {2,0x1A,0x00}, {2,0x1A,0x01},
    {3,0x21,0x01,0x00}, {3,0x22,0x00,0x01}, {3,0x22,0xF1,0x90}, {3,0x22,0x01,0x00},
    {4,0x23,0x00,0x00,0x00}, {2,0x12,0x00}, {3,0x13,0x00,0x00}, {1,0x13},
    {4,0x18,0x00,0x00,0x00}, {2,0x18,0x00}, {3,0x17,0x00,0x00} };
  bool up = false;
  for (auto &q : R) {
    if (!up) {
      fbhBreak(0, 300); fbhBreak(25, 25);
      Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
      const uint8_t sc[] = {0x81}; String r = fbhKwpAsk(sc, 1, k);
      if (k != 1) { rep += "81 failed: " + r + "\n"; Serial2.end(); delay(1000); continue; }
      up = true;
    }
    String r = fbhKwpAsk(q + 1, q[0], k);
    String t; for (int i = 1; i <= q[0]; i++) { char h[4]; snprintf(h, sizeof h, "%02X ", q[i]); t += h; }
    rep += t + ": " + (k == 1 ? "ACK " : k == -1 ? "nrc " : k == 0 ? "none " : "? ") + r + "\n";
    if (k == 0) { up = false; Serial2.end(); delay(500); }
    delay(80);
  }
  const uint8_t stop[] = {0x82};
  if (up) rep += "82: " + fbhKwpAsk(stop, 1, k) + "\n";
  Serial2.end(); serial2Up = false;
  return rep;
}

// /fbh?kwp=6 — (a) W-Bus read commands wrapped as KWP SIDs over the fast-init link (51 0A,
// 51 0B, 50 05, 56 01: reads in W-Bus terms); (b) 5-baud init of address 0x51 (as the BCU wakes),
// then 1A 80 / 21 01 / 3E. Read only.
static void fbh5Baud(uint8_t addr) {
  Serial2.end(); pinMode(PIN_KTX, OUTPUT);
  auto bit = [](bool hi) { digitalWrite(PIN_KTX, (hi ^ KLINE_INVERT) ? HIGH : LOW); delay(200); };
  digitalWrite(PIN_KTX, KLINE_INVERT ? LOW : HIGH); delay(300);   // W0 idle
  bit(false);                                                     // start
  for (int i = 0; i < 8; i++) bit(addr >> i & 1);                // LSB first
  digitalWrite(PIN_KTX, KLINE_INVERT ? LOW : HIGH);               // stop + idle
}
static String fbhKwpMore() {
  String rep; int k; fbhKwpLenByte = false;
  // (a)
  fbhBreak(0, 300); fbhBreak(25, 25);
  Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  const uint8_t sc[] = {0x81};
  rep += "fast 81: " + fbhKwpAsk(sc, 1, k) + "\n";
  if (k == 1) {
    static const uint8_t W[][3] = { {2,0x51,0x0A}, {2,0x51,0x0B}, {2,0x50,0x05}, {2,0x56,0x01}, {1,0x51,0}, {1,0x50,0} };
    for (auto &q : W) {
      String r = fbhKwpAsk(q + 1, q[0], k);
      char t[12]; snprintf(t, sizeof t, "%02X %02X: ", q[1], q[0] > 1 ? q[2] : 0);
      rep += String(t) + (k == 1 ? "ACK " : k == -1 ? "nrc " : "none ") + r + "\n"; delay(80);
    }
    const uint8_t stop[] = {0x82}; rep += "82: " + fbhKwpAsk(stop, 1, k) + "\n";
  }
  Serial2.end(); delay(3000);                       // let the link time out fully
  // (b)
  fbh5Baud(FBH_KWP);
  Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  uint8_t rx[16]; size_t got = 0; uint32_t t0 = millis();
  while (millis() - t0 < 600 && got < 3) { if (Serial2.available()) rx[got++] = Serial2.read(); else delay(1); }
  rep += "5-baud 51: " + toHex(rx, got);
  if (got == 3 && rx[0] == 0x55) {
    delay(30);
    uint8_t inv = ~rx[2]; Serial2.write(&inv, 1); Serial2.flush();
    uint8_t r2[8]; size_t g2 = 0; t0 = millis();
    while (millis() - t0 < 300 && g2 < sizeof r2) { if (Serial2.available()) r2[g2++] = Serial2.read(); else delay(1); }
    rep += " | after ~KB2: " + toHex(r2, g2) + "\n";
    delay(60);
    static const uint8_t Q[][3] = { {2,0x1A,0x80}, {2,0x21,0x01}, {1,0x3E,0}, {2,0x51,0x0A} };
    for (auto &q : Q) {
      String r = fbhKwpAsk(q + 1, q[0], k);
      char t[12]; snprintf(t, sizeof t, "%02X %02X: ", q[1], q[0] > 1 ? q[2] : 0);
      rep += String(t) + (k == 1 ? "ACK " : k == -1 ? "nrc " : "none ") + r + "\n"; delay(80);
    }
    const uint8_t stop[] = {0x82}; rep += "82: " + fbhKwpAsk(stop, 1, k) + "\n";
  } else rep += "\n";
  Serial2.end(); serial2Up = false;
  return rep;
}

// /fbh?kwp=7 — tester (source) address sweep 00..FF with testerPresent (3E) and 1A 80. Lists
// anything that is not NRC 12.
static String fbhKwpSrcSweep() {
  String rep; int k; fbhKwpLenByte = false; int n12 = 0, nNone = 0;
  fbhBreak(0, 300); fbhBreak(25, 25);
  Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  const uint8_t sc[] = {0x81};
  rep += "81: " + fbhKwpAsk(sc, 1, k) + "\n";
  if (k != 1) { Serial2.end(); serial2Up = false; return rep; }
  for (int src = 0; src < 256; src++) {
    for (int q = 0; q < 2; q++) {
      uint8_t f[6]; uint8_t L = 0;
      if (q == 0) { f[L++] = 0x81; f[L++] = FBH_KWP; f[L++] = src; f[L++] = 0x3E; }
      else        { f[L++] = 0x82; f[L++] = FBH_KWP; f[L++] = src; f[L++] = 0x1A; f[L++] = 0x80; }
      uint8_t cs = 0; for (uint8_t i = 0; i < L; i++) cs += f[i]; f[L++] = cs;
      String r = fbhSendRaw(f, L);
      if (r.length() == 0) { nNone++; }
      else if (r.indexOf(" 7F ") >= 0 && r.endsWith(String(" 12 ") + "") ) { n12++; }
      else if (r.indexOf(" 12 ") == 12) { n12++; }
      else { char t[16]; snprintf(t, sizeof t, "src %02X %s: ", src, q ? "1A80" : "3E"); rep += String(t) + r + "\n"; }
      delay(60);
    }
  }
  rep += String("nrc12 ") + n12 + ", none " + nNone + "\n";
  const uint8_t stop[] = {0x82}; rep += "82: " + fbhKwpAsk(stop, 1, k) + "\n";
  Serial2.end(); serial2Up = false;
  return rep;
}

// ---- BMW DS2 (T-28 lead, 2026-12-03) -------------------------------------------------------
// Webasto's Thermo Test manual files the D2 heater as "TT-Z BMW" over K-line, and BMW's SGBD for
// that heater generation (ZUHEIZ) is DS2: 9600 8E1, no init, frame <addr> <len> <data…> <xor>,
// len counting the whole frame. Read only by construction: only IDENT (00) and FS_LESEN (04) can
// be sent. Never 05 (FS_LOESCHEN) or any STEUERN job.
//   /fbh?ds2=1  quick test (0x6B at 8E1 and 8N1), then a background IDENT sweep over 00..FF,
//               one address per loop pass so the web server stays responsive
//   /fbh?ds2=0  progress and everything heard so far
static int    ds2Next = -1;                       // -1 idle, 0..255 next address, 256 done
static String ds2Rep;
static int    ds2Hits = 0;

// Returns 1 valid reply, 2 bytes but not a valid DS2 frame, 0 silence, -3 refused.
static int ds2Ask(uint8_t addr, uint8_t cmd, String &raw) {
  raw = "";
  if (cmd != 0x00 && cmd != 0x04) return -3;
  uint8_t f[4] = { addr, 0x04, cmd, 0 };
  f[3] = f[0] ^ f[1] ^ f[2];
  while (Serial2.available()) Serial2.read();
  Serial2.write(f, 4); Serial2.flush();
  uint8_t rx[96]; size_t got = 0; uint32_t t0 = millis(), last = millis();
  while (millis() - t0 < 350 && got < sizeof rx) {
    if (Serial2.available()) { rx[got++] = Serial2.read(); last = millis(); }
    else if (got > 4 && millis() - last > 40) break;
    else delay(1);
  }
  size_t from = (got >= 4 && memcmp(rx, f, 4) == 0) ? 4 : 0;
  if (got <= from) return 0;
  raw = toHex(rx + from, got - from);
  for (size_t i = from; i + 2 < got; i++) {        // find <addr> <len> … <xor> with xor over all = 0
    uint8_t L = rx[i + 1];
    if (L < 4 || i + L > got) continue;
    uint8_t x = 0; for (size_t k = i; k < i + L; k++) x ^= rx[k];
    if (x == 0) return 1;
  }
  return 2;
}
static void ds2OpenUart(uint32_t cfg) {
  Serial2.end(); serial2Up = false; fbhOpen = false;
  Serial2.begin(9600, cfg, PIN_KRX, PIN_KTX, KLINE_INVERT);
  delay(50); while (Serial2.available()) Serial2.read();
}
static String ds2Line(const char *what, uint8_t addr, int r, const String &raw) {
  char t[40]; snprintf(t, sizeof t, "%s %02X: ", what, addr);
  return String(t) + (r == 1 ? "VALID " : r == 2 ? "bytes " : r == 0 ? "silent" : "refused") + " " + raw + "\n";
}
static String ds2Quick() {
  String rep, raw; int r;
  ds2OpenUart(SERIAL_8E1);
  r = ds2Ask(0x6B, 0x00, raw); rep += ds2Line("8E1 IDENT", 0x6B, r, raw);
  if (r == 1) { delay(60); r = ds2Ask(0x6B, 0x04, raw); rep += ds2Line("8E1 FS_LESEN", 0x6B, r, raw); }
  ds2OpenUart(SERIAL_8N1);
  r = ds2Ask(0x6B, 0x00, raw); rep += ds2Line("8N1 IDENT", 0x6B, r, raw);
  ds2OpenUart(SERIAL_8E1);
  return rep;
}
static void ds2Step() {                             // one sweep address per call
  if (ds2Next < 0 || ds2Next > 255) return;
  String raw; uint8_t a = (uint8_t)ds2Next;
  int r = ds2Ask(a, 0x00, raw);
  if (r != 0) {
    ds2Hits++; ds2Rep += ds2Line("sweep IDENT", a, r, raw);
    if (r == 1) { delay(60); r = ds2Ask(a, 0x04, raw); ds2Rep += ds2Line("sweep FS_LESEN", a, r, raw); }
  }
  delay(30);
  if (++ds2Next > 255) {
    ds2Rep += String("sweep done: ") + ds2Hits + " address(es) answered\n";
    Serial.print(ds2Rep);
    Serial2.end(); serial2Up = false;
  }
}

// ---- KWP 0x51 background sweeps (/fbh?ksw=1 sessions 10 xx, ksw=2 tester address with 3E) ----
// One request per loop pass. Only replies that are not NRC 12 are recorded. 10 02 and 10 85
// (programming sessions) are skipped.
static int    kswMode = 0, kswNext = -1;
static bool   kswUp = false;
static String kswRep;
static int    kswN12 = 0, kswSilent = 0;
static bool kswOpen() {
  int k; fbhKwpLenByte = false;
  fbhBreak(0, 300); fbhBreak(25, 25);
  Serial2.begin(10400, SERIAL_8N1, PIN_KRX, PIN_KTX, KLINE_INVERT);
  const uint8_t sc[] = {0x81};
  fbhKwpAsk(sc, 1, k);
  return k == 1;
}
static void kswStep() {
  if (kswNext < 0 || kswNext > 255) return;
  if (!kswUp) { kswUp = kswOpen(); if (!kswUp) { kswRep += "reconnect failed\n"; delay(1000); return; } }
  uint8_t v = (uint8_t)kswNext; String r;
  if (kswMode == 1) {
    if (v == 0x02 || v == 0x85) { kswNext++; return; }
    uint8_t b[2] = {0x10, v}; int k; r = fbhKwpAsk(b, 2, k);
  } else {
    uint8_t f[5] = {0x81, FBH_KWP, v, 0x3E, 0}; for (int i = 0; i < 4; i++) f[4] += f[i];
    r = fbhSendRaw(f, 5);
  }
  if (r.length() == 0) { kswSilent++; kswUp = false; Serial2.end(); }
  else if (r.indexOf(" 7F ") >= 0 && r.indexOf(" 12 ") >= 0) kswN12++;
  else { char t[24]; snprintf(t, sizeof t, kswMode == 1 ? "10 %02X: " : "src %02X 3E: ", v); kswRep += String(t) + r + "\n"; }
  delay(60);
  if (++kswNext > 255) {
    int k; const uint8_t stop[] = {0x82};
    if (kswUp) fbhKwpAsk(stop, 1, k);
    Serial2.end(); serial2Up = false; kswUp = false;
    kswRep += String("done: nrc12 ") + kswN12 + ", silent " + kswSilent + "\n";
  }
}

static void fbhTick() {
  if (ds2Next >= 0 && ds2Next <= 255) { ds2Step(); return; }
  if (kswNext >= 0 && kswNext <= 255) { kswStep(); return; }   // DS2 sweep owns the line
  uint32_t now = millis();
  if (fbhLastFull == 0 || now - fbhLastFull > FBH_FULL_MS) { fbhLastFull = now; fbhLastStatus = now; fbhRead(true); return; }
  if (now - fbhLastStatus > FBH_STATUS_MS) { fbhLastStatus = now; fbhRead(false); }
}

// /fbh            → the last full read (text)
// /fbh?mode=1|0   → FBH mode on/off (persisted). On: stop all Td5/SLABS traffic first.
// /fbh?read=1     → a full read now (FBH mode only)
// /fbh?probe=1    → protocol sweep: listen, W-Bus variants, KWP fast init (FBH mode only, ~30 s)
static void handleFbh() {
  if (server.hasArg("mode")) {
    bool on = server.arg("mode") != "0";
    if (on && !fbhMode) { sessionUp = false; holdDrop(); endSession(); }   // leave pin-7 traffic cleanly
    if (!on && fbhMode) wbusClose();
    fbhMode = on; prefs.putBool("fbh", fbhMode);
    fbhLastFull = 0; lastBeat = 0;
  }
  if (fbhMode && server.hasArg("ksw")) {
    String a = server.arg("ksw");
    if (a == "1" || a == "2") {
      fbhLastFull = millis(); fbhLastStatus = millis();
      kswMode = a.toInt(); kswNext = 0; kswUp = false; kswN12 = 0; kswSilent = 0;
      kswRep = kswMode == 1 ? "sweep 10 00..FF\n" : "sweep tester address 00..FF with 3E\n";
    }
    String st = kswNext < 0 ? String("idle") : kswNext > 255 ? String("done") :
                String("sweeping, next ") + String(kswNext, HEX);
    server.send(200, "text/plain", "ksw " + st + "\n" + kswRep); return;
  }
  if (fbhMode && server.hasArg("ds2")) {
    if (server.arg("ds2") == "1") {
      fbhLastFull = millis(); fbhLastStatus = millis();
      ds2Rep = ds2Quick(); ds2Hits = 0; ds2Next = 0;
      ds2Rep += "sweep 00..FF started (IDENT only), poll /fbh?ds2=0\n";
    }
    String st = ds2Next < 0 ? String("idle") : ds2Next > 255 ? String("done") :
                String("sweeping, next ") + String(ds2Next, HEX);
    server.send(200, "text/plain", "ds2 " + st + "\n" + ds2Rep); return;
  }
  if (fbhMode && server.hasArg("kwp")) {
    fbhKwpLenByte = server.arg("kwp") == "2";          // kwp=1 short frames, kwp=2 length byte
    if (server.arg("kwp") == "7") {
      fbhLastFull = millis(); fbhLastStatus = millis();
      String r = fbhKwpSrcSweep(); Serial.print(r);
      server.send(200, "text/plain", r); return;
    }
    if (server.arg("kwp") == "6") {
      fbhLastFull = millis(); fbhLastStatus = millis();
      String r = fbhKwpMore(); Serial.print(r);
      server.send(200, "text/plain", r); return;
    }
    if (server.arg("kwp") == "5") {
      fbhLastFull = millis(); fbhLastStatus = millis();
      String r = fbhKwpParams(); Serial.print(r);
      server.send(200, "text/plain", r); return;
    }
    if (server.arg("kwp") == "4") {
      fbhLastFull = millis(); fbhLastStatus = millis();
      String r = fbhKwpVariants(); Serial.print(r);
      server.send(200, "text/plain", r); return;
    }
    if (server.arg("kwp") == "3") {                    // sweep
      fbhLastFull = millis(); fbhLastStatus = millis();
      String r = fbhKwpSweep(); Serial.print(r);
      server.send(200, "text/plain", r); return;
    }
    fbhLastFull = millis(); fbhLastStatus = millis();
    String r = fbhKwp(); Serial.print(r);
    server.send(200, "text/plain", r); return;
  }
  if (fbhMode && server.hasArg("probe")) {
    fbhLastFull = millis(); fbhLastStatus = millis();
    String r = fbhProbe(); Serial.print(r);
    server.send(200, "text/plain", r); return;
  }
  if (fbhMode && server.hasArg("read")) { fbhLastFull = millis(); fbhLastStatus = millis(); fbhRead(true); }
  server.send(200, "text/plain", String("fbh_mode=") + (fbhMode ? 1 : 0) + "\n" +
              (fbhReport.length() ? fbhReport : String("(no full read yet)\n")));
}

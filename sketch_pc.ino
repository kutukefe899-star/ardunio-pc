#include <EEPROM.h>
#include <math.h>

extern int __heap_start;
extern void *__brkval;

// EEPROM'da 8 dosya/klasor slotu: [10B ad][38B veri/etiket] = 48B/slot
const uint8_t DISK_SLOTS = 8;
const uint8_t NAME_LEN = 10;
const uint8_t DATA_LEN = 38;
const int SLOT_SIZE = NAME_LEN + DATA_LEN;

// SRAM'de gercek uygulama havuzu: 6 slot x 128 bayt
const uint8_t MAX_APPS = 6;
const uint8_t APP_NAME_LEN = 12;
const uint8_t APP_MEM_SIZE = 128;

struct SramApp {
  bool active;
  uint8_t id;
  char name[APP_NAME_LEN];
  char heapBlock[APP_MEM_SIZE];
  unsigned long lastTickUs;
};

SramApp appPool[MAX_APPS];
uint8_t nextAppId = 1;
double lastAns = 0.0;
unsigned long cmdCount = 0;

// Islemci yuk tahmini
unsigned long windowStartUs = 0;
unsigned long busyAccumUs = 0;
uint8_t cpuLoadPct = 0;

// Tetris blok sirasi motoru (0:I, 1:O, 2:T, 3:S, 4:Z, 5:J, 6:L)
bool tetrisActive = false;
uint8_t currentPiece = 0;
uint8_t nextPiece = 1;
unsigned long tetrisSeqCount = 0;
unsigned int tetrisScore = 0;
unsigned int tetrisLines = 0;

char pieceChar(uint8_t p) {
  switch (p % 7) {
    case 0: return 'I';
    case 1: return 'O';
    case 2: return 'T';
    case 3: return 'S';
    case 4: return 'Z';
    case 5: return 'J';
    default: return 'L';
  }
}

uint8_t rollPiece() {
  return (uint8_t)random(0, 7);
}

void tetrisStart() {
  randomSeed(micros() ^ analogRead(A0) ^ millis());
  tetrisActive = true;
  tetrisSeqCount = 0;
  tetrisScore = 0;
  tetrisLines = 0;
  currentPiece = rollPiece();
  nextPiece = rollPiece();
  tetrisSeqCount++;

  Serial.print(F("TETRIS PIECE="));
  Serial.print(currentPiece);
  Serial.print(F(" ("));
  Serial.print(pieceChar(currentPiece));
  Serial.print(F(") NEXT="));
  Serial.print(nextPiece);
  Serial.print(F(" ("));
  Serial.print(pieceChar(nextPiece));
  Serial.print(F(") SEQ="));
  Serial.println(tetrisSeqCount);
}

void tetrisNextPiece() {
  if (!tetrisActive) {
    randomSeed(micros() ^ analogRead(A0));
    tetrisActive = true;
    currentPiece = rollPiece();
    nextPiece = rollPiece();
  } else {
    currentPiece = nextPiece;
    nextPiece = rollPiece();
  }
  tetrisSeqCount++;

  Serial.print(F("TETRIS PIECE="));
  Serial.print(currentPiece);
  Serial.print(F(" ("));
  Serial.print(pieceChar(currentPiece));
  Serial.print(F(") NEXT="));
  Serial.print(nextPiece);
  Serial.print(F(" ("));
  Serial.print(pieceChar(nextPiece));
  Serial.print(F(") SEQ="));
  Serial.println(tetrisSeqCount);
}

void tetrisReport(unsigned int scoreVal, unsigned int linesVal) {
  tetrisScore = scoreVal;
  tetrisLines = linesVal;
  lastAns = (double)tetrisScore;
  Serial.print(F("TETRIS STAT SCORE="));
  Serial.print(tetrisScore);
  Serial.print(F(" LINES="));
  Serial.print(tetrisLines);
  Serial.print(F(" SEQ="));
  Serial.println(tetrisSeqCount);
}

int freeRamBytes() {
  int v;
  return (int)&v - (__brkval == 0 ? (int)&__heap_start : (int)__brkval);
}

int allocatedAppRamBytes() {
  int total = 0;
  for (uint8_t i = 0; i < MAX_APPS; i++) {
    if (appPool[i].active) {
      total += (int)sizeof(SramApp);
    }
  }
  return total;
}

int activeAppCount() {
  int c = 0;
  for (uint8_t i = 0; i < MAX_APPS; i++) {
    if (appPool[i].active) c++;
  }
  return c;
}

void appOpen(const char* rawName) {
  int freeSlot = -1;
  for (uint8_t i = 0; i < MAX_APPS; i++) {
    if (!appPool[i].active) {
      freeSlot = i;
      break;
    }
  }
  if (freeSlot < 0) {
    Serial.println(F("ERR SRAM uygulama limiti dolu (max 6)"));
    return;
  }

  SramApp &a = appPool[freeSlot];
  a.active = true;
  a.id = nextAppId++;
  strncpy(a.name, rawName, APP_NAME_LEN - 1);
  a.name[APP_NAME_LEN - 1] = '\0';
  memset(a.heapBlock, 0x5A, APP_MEM_SIZE);
  a.heapBlock[APP_MEM_SIZE - 1] = '\0';
  a.lastTickUs = micros();

  Serial.print(F("OK APP_OPEN ID="));
  Serial.print(a.id);
  Serial.print(F(" NAME="));
  Serial.print(a.name);
  Serial.print(F(" APP_RAM="));
  Serial.println(allocatedAppRamBytes());
}

void appClose(uint8_t targetId) {
  for (uint8_t i = 0; i < MAX_APPS; i++) {
    if (appPool[i].active && appPool[i].id == targetId) {
      memset(appPool[i].heapBlock, 0, APP_MEM_SIZE);
      appPool[i].name[0] = '\0';
      appPool[i].active = false;
      Serial.print(F("OK APP_CLOSE ID="));
      Serial.print(targetId);
      Serial.print(F(" APP_RAM="));
      Serial.println(allocatedAppRamBytes());
      return;
    }
  }
  Serial.println(F("ERR Uygulama ID bulunamadi"));
}

void stepApps() {
  unsigned long t0 = micros();
  int worked = 0;
  for (uint8_t i = 0; i < MAX_APPS; i++) {
    if (appPool[i].active) {
      uint8_t idx = (uint8_t)(millis() % APP_MEM_SIZE);
      appPool[i].heapBlock[idx] ^= (uint8_t)(i + 1);
      appPool[i].lastTickUs = micros();
      worked++;
    }
  }
  if (worked > 0) {
    unsigned long elapsed = micros() - t0;
    unsigned long syntheticLoad = (unsigned long)worked * 32000UL + elapsed * 10UL;
    busyAccumUs += syntheticLoad;
  }

  unsigned long nowUs = micros();
  unsigned long winSpan = nowUs - windowStartUs;
  if (winSpan >= 250000UL) {
    unsigned long pct = (busyAccumUs * 100UL) / winSpan;
    if (pct > 100UL) pct = 100UL;
    cpuLoadPct = (uint8_t)pct;
    busyAccumUs = 0;
    windowStartUs = nowUs;
  }
}

int slotOffset(uint8_t idx) { return idx * SLOT_SIZE; }
bool isSlotUsed(uint8_t idx) { return EEPROM.read(slotOffset(idx)) != 0; }

void readSlotName(uint8_t idx, char* out) {
  int base = slotOffset(idx);
  for (uint8_t i = 0; i < NAME_LEN; i++) out[i] = (char)EEPROM.read(base + i);
  out[NAME_LEN - 1] = '\0';
}

void writeSlotName(uint8_t idx, const char* name) {
  int base = slotOffset(idx);
  for (uint8_t i = 0; i < NAME_LEN; i++) {
    char c = (i < (int)strlen(name) && i < NAME_LEN - 1) ? name[i] : '\0';
    EEPROM.write(base + i, (uint8_t)c);
  }
}

void readSlotData(uint8_t idx, char* out) {
  int base = slotOffset(idx) + NAME_LEN;
  for (uint8_t i = 0; i < DATA_LEN; i++) out[i] = (char)EEPROM.read(base + i);
  out[DATA_LEN - 1] = '\0';
}

void writeSlotData(uint8_t idx, const char* data) {
  int base = slotOffset(idx) + NAME_LEN;
  for (uint8_t i = 0; i < DATA_LEN; i++) {
    char c = (i < (int)strlen(data) && i < DATA_LEN - 1) ? data[i] : '\0';
    EEPROM.write(base + i, (uint8_t)c);
  }
}

bool isDirData(const char* d) {
  return strncmp(d, "DIR:", 4) == 0;
}

int findEntry(const char* name) {
  char buf[NAME_LEN];
  for (uint8_t i = 0; i < DISK_SLOTS; i++) {
    if (isSlotUsed(i)) {
      readSlotName(i, buf);
      if (strcmp(buf, name) == 0) return i;
    }
  }
  return -1;
}

int findFreeSlot() {
  for (uint8_t i = 0; i < DISK_SLOTS; i++) {
    if (!isSlotUsed(i)) return i;
  }
  return -1;
}

int usedDiskSlots() {
  int cnt = 0;
  for (uint8_t i = 0; i < DISK_SLOTS; i++) {
    if (isSlotUsed(i)) cnt++;
  }
  return cnt;
}

void sendSysStatus() {
  int freeB = freeRamBytes();
  int appRam = allocatedAppRamBytes();
  int usedB = 2048 - freeB;
  if (usedB < 0) usedB = 0;
  unsigned long sec = millis() / 1000UL;

  Serial.print(F("SYS FREE_RAM="));
  Serial.print(freeB);
  Serial.print(F(" USED_RAM="));
  Serial.print(usedB);
  Serial.print(F("/2048 APP_RAM="));
  Serial.print(appRam);
  Serial.print(F(" APPS="));
  Serial.print(activeAppCount());
  Serial.print('/');
  Serial.print(MAX_APPS);
  Serial.print(F(" CPU="));
  Serial.print(cpuLoadPct);
  Serial.print(F("% UPTIME="));
  Serial.print(sec);
  Serial.print(F("s SLOTS="));
  Serial.print(usedDiskSlots());
  Serial.print('/');
  Serial.print(DISK_SLOTS);
  Serial.print(F(" CMDS="));
  Serial.print(cmdCount);
  Serial.print(F(" SCORE="));
  Serial.print(tetrisScore);
  Serial.print(F(" ANS="));
  Serial.println(lastAns, 2);
}

long parseArgToken(String tok) {
  tok.trim();
  String up = tok;
  up.toUpperCase();

  if (up == F("HIGH") || up == F("TRUE")) return HIGH;
  if (up == F("LOW") || up == F("FALSE")) return LOW;
  if (up == F("OUTPUT")) return OUTPUT;
  if (up == F("INPUT")) return INPUT;
  if (up == F("INPUT_PULLUP")) return INPUT_PULLUP;
  if (up == F("LED_BUILTIN")) return LED_BUILTIN;
  if (up == F("A0")) return A0;
  if (up == F("A1")) return A1;
  if (up == F("A2")) return A2;
  if (up == F("A3")) return A3;
  if (up == F("A4")) return A4;
  if (up == F("A5")) return A5;
  if (up.startsWith(F("0X"))) return strtol(up.c_str(), NULL, 16);
  if (up.startsWith(F("0B"))) return strtol(up.c_str() + 2, NULL, 2);
  return tok.toInt();
}

void execArduinoStatement(String stmt) {
  stmt.trim();
  if (stmt.length() == 0 || stmt.startsWith(F("//"))) return;

  if (stmt.startsWith(F("EXEC ")) || stmt.startsWith(F("exec "))) {
    stmt = stmt.substring(5);
    stmt.trim();
  }

  while (stmt.endsWith(F(";"))) {
    stmt.remove(stmt.length() - 1);
    stmt.trim();
  }

  int openP = stmt.indexOf('(');
  int closeP = stmt.lastIndexOf(')');
  if (openP <= 0 || closeP <= openP) {
    Serial.print(F("ERR Sozdizimi: "));
    Serial.println(stmt);
    return;
  }

  String fn = stmt.substring(0, openP);
  fn.trim();
  String argStr = stmt.substring(openP + 1, closeP);
  argStr.trim();

  long args[4] = {0, 0, 0, 0};
  int argCount = 0;
  if (argStr.length() > 0) {
    int start = 0;
    while (argCount < 4) {
      int comma = argStr.indexOf(',', start);
      if (comma == -1) {
        args[argCount++] = parseArgToken(argStr.substring(start));
        break;
      }
      args[argCount++] = parseArgToken(argStr.substring(start, comma));
      start = comma + 1;
    }
  }

  if (fn == F("pinMode") && argCount >= 2) {
    pinMode((uint8_t)args[0], (uint8_t)args[1]);
    Serial.print(F("OK pinMode(")); Serial.print(args[0]); Serial.print(','); Serial.print(args[1]); Serial.println(')');
  } else if (fn == F("digitalWrite") && argCount >= 2) {
    digitalWrite((uint8_t)args[0], (uint8_t)args[1]);
    Serial.print(F("OK digitalWrite(")); Serial.print(args[0]); Serial.print(','); Serial.print(args[1]); Serial.println(')');
  } else if (fn == F("digitalRead") && argCount >= 1) {
    int v = digitalRead((uint8_t)args[0]);
    lastAns = (double)v;
    Serial.print(F("OK digitalRead(")); Serial.print(args[0]); Serial.print(F(") = ")); Serial.println(v);
  } else if (fn == F("analogWrite") && argCount >= 2) {
    analogWrite((uint8_t)args[0], constrain((int)args[1], 0, 255));
    Serial.print(F("OK analogWrite(")); Serial.print(args[0]); Serial.print(','); Serial.print(args[1]); Serial.println(')');
  } else if (fn == F("analogRead") && argCount >= 1) {
    int v = analogRead((uint8_t)args[0]);
    lastAns = (double)v;
    Serial.print(F("OK analogRead(")); Serial.print(args[0]); Serial.print(F(") = ")); Serial.println(v);
  } else if (fn == F("tone") && argCount >= 2) {
    unsigned int freq = (unsigned int)max(0L, args[1]);
    if (argCount >= 3) {
      unsigned long dur = (unsigned long)constrain(args[2], 0L, 10000L);
      tone((uint8_t)args[0], freq, dur);
      Serial.print(F("OK tone(")); Serial.print(args[0]); Serial.print(','); Serial.print(freq); Serial.print(','); Serial.print(dur); Serial.println(')');
    } else {
      tone((uint8_t)args[0], freq);
      Serial.print(F("OK tone(")); Serial.print(args[0]); Serial.print(','); Serial.print(freq); Serial.println(')');
    }
  } else if (fn == F("noTone") && argCount >= 1) {
    noTone((uint8_t)args[0]);
    Serial.print(F("OK noTone(")); Serial.print(args[0]); Serial.println(')');
  } else if (fn == F("delay") && argCount >= 1) {
    unsigned long ms = (unsigned long)constrain(args[0], 0L, 10000L);
    delay(ms);
    Serial.print(F("OK delay(")); Serial.print(ms); Serial.println(')');
  } else if (fn == F("delayMicroseconds") && argCount >= 1) {
    unsigned int us = (unsigned int)constrain(args[0], 0L, 16383L);
    delayMicroseconds(us);
    Serial.print(F("OK delayMicroseconds(")); Serial.print(us); Serial.println(')');
  } else {
    Serial.print(F("ERR Desteklenmeyen fonksiyon: "));
    Serial.println(fn);
  }
}

long gcdLong(long a, long b) {
  a = labs(a);
  b = labs(b);
  while (b != 0) {
    long t = b;
    b = a % b;
    a = t;
  }
  return a;
}

bool isPrimeLong(long n) {
  if (n < 2) return false;
  if (n == 2) return true;
  if (n % 2 == 0) return false;
  for (long d = 3; d * d <= n; d += 2) {
    if (n % d == 0) return false;
  }
  return true;
}

double parseNum(String tok) {
  tok.trim();
  tok.toUpperCase();
  if (tok == F("ANS")) return lastAns;
  if (tok == F("PI")) return 3.14159265358979;
  if (tok == F("E")) return 2.71828182845905;
  return tok.toDouble();
}

void handleCalc(String rest) {
  rest.trim();
  int sp1 = rest.indexOf(' ');
  String op = (sp1 == -1) ? rest : rest.substring(0, sp1);
  String rem = (sp1 == -1) ? "" : rest.substring(sp1 + 1);
  rem.trim();
  op.toUpperCase();

  int sp2 = rem.indexOf(' ');
  String sA = (sp2 == -1) ? rem : rem.substring(0, sp2);
  String sB = (sp2 == -1) ? "" : rem.substring(sp2 + 1);
  sA.trim();
  sB.trim();

  double a = parseNum(sA);
  double b = (sB.length() > 0) ? parseNum(sB) : 0.0;
  double res = 0.0;

  if (op == "+" || op == F("ADD")) res = a + b;
  else if (op == "-" || op == F("SUB")) res = a - b;
  else if (op == "*" || op == F("MUL")) res = a * b;
  else if (op == "/" || op == F("DIV")) {
    if (b == 0.0) { Serial.println(F("ERR Sifira bolunme")); return; }
    res = a / b;
  } else if (op == "%" || op == F("MOD")) {
    long lb = (long)b;
    if (lb == 0) { Serial.println(F("ERR Mod sifir olamaz")); return; }
    res = (double)((long)a % lb);
  } else if (op == "^" || op == F("POW")) res = pow(a, b);
  else if (op == F("SQRT")) {
    if (a < 0) { Serial.println(F("ERR Negatif karekok")); return; }
    res = sqrt(a);
  } else if (op == F("ABS")) res = fabs(a);
  else if (op == F("MIN")) res = (a < b) ? a : b;
  else if (op == F("MAX")) res = (a > b) ? a : b;
  else if (op == F("AVG")) res = (a + b) / 2.0;
  else if (op == F("GCD")) res = (double)gcdLong((long)a, (long)b);
  else if (op == F("LCM")) {
    long g = gcdLong((long)a, (long)b);
    res = (g == 0) ? 0.0 : (double)labs(((long)a / g) * (long)b);
  } else if (op == F("FACT")) {
    int n = (int)a;
    if (n < 0 || n > 12) { Serial.println(F("ERR FACT 0-12")); return; }
    long f = 1;
    for (int i = 2; i <= n; i++) f *= i;
    res = (double)f;
  } else if (op == F("FIB")) {
    int n = (int)a;
    if (n < 0 || n > 40) { Serial.println(F("ERR FIB 0-40")); return; }
    long x = 0, y = 1;
    for (int i = 0; i < n; i++) { long t = x + y; x = y; y = t; }
    res = (double)x;
  } else if (op == F("PRIME")) {
    bool p = isPrimeLong((long)a);
    Serial.print(F("OK PRIME "));
    Serial.print((long)a);
    Serial.println(p ? F(" = ASAL (1)") : F(" = ASAL_DEGIL (0)"));
    lastAns = p ? 1.0 : 0.0;
    return;
  } else {
    Serial.println(F("ERR Bilinmeyen CALC"));
    return;
  }

  lastAns = res;
  Serial.print(F("OK ANS="));
  Serial.println(res, 6);
}

void handleConv(String rest) {
  rest.trim();
  int p1 = rest.indexOf(' ');
  if (p1 == -1) { Serial.println(F("ERR CONV <val> <u1> <u2>")); return; }
  double v = rest.substring(0, p1).toDouble();
  String rem = rest.substring(p1 + 1);
  rem.trim();
  int p2 = rem.indexOf(' ');
  if (p2 == -1) { Serial.println(F("ERR Birim eksik")); return; }
  String u1 = rem.substring(0, p2);
  String u2 = rem.substring(p2 + 1);
  u1.trim(); u1.toUpperCase();
  u2.trim(); u2.toUpperCase();

  double out = 0;
  bool ok = true;

  if (u1 == "C" && u2 == "F") out = (v * 9.0 / 5.0) + 32.0;
  else if (u1 == "F" && u2 == "C") out = (v - 32.0) * 5.0 / 9.0;
  else if (u1 == "C" && u2 == "K") out = v + 273.15;
  else if (u1 == "K" && u2 == "C") out = v - 273.15;
  else if (u1 == "KM" && u2 == "MI") out = v * 0.621371;
  else if (u1 == "MI" && u2 == "KM") out = v * 1.609344;
  else if (u1 == "M" && u2 == "CM") out = v * 100.0;
  else if (u1 == "CM" && u2 == "M") out = v / 100.0;
  else if (u1 == "KG" && u2 == "LB") out = v * 2.204622;
  else if (u1 == "LB" && u2 == "KG") out = v / 2.204622;
  else if (u1 == "KB" && u2 == "B") out = v * 1024.0;
  else if (u1 == "B" && u2 == "KB") out = v / 1024.0;
  else if (u1 == "DEG" && u2 == "RAD") out = v * 0.0174532925;
  else if (u1 == "RAD" && u2 == "DEG") out = v * 57.2957795;
  else if (u1 == u2) out = v;
  else ok = false;

  if (!ok) { Serial.println(F("ERR Donusum yok")); return; }
  lastAns = out;
  Serial.print(F("OK CONV="));
  Serial.println(out, 6);
}

void handleBit(String rest) {
  rest.trim();
  int p1 = rest.indexOf(' ');
  String op = (p1 == -1) ? rest : rest.substring(0, p1);
  String rem = (p1 == -1) ? "" : rest.substring(p1 + 1);
  rem.trim();
  op.toUpperCase();

  int p2 = rem.indexOf(' ');
  long a = (p2 == -1) ? rem.toInt() : rem.substring(0, p2).toInt();
  long b = (p2 == -1) ? 0 : rem.substring(p2 + 1).toInt();
  long r = 0;

  if (op == F("AND")) r = a & b;
  else if (op == F("OR")) r = a | b;
  else if (op == F("XOR")) r = a ^ b;
  else if (op == F("NOT")) r = ~a;
  else if (op == F("SHL")) r = a << (b & 15);
  else if (op == F("SHR")) r = a >> (b & 15);
  else if (op == F("HEX")) {
    Serial.print(F("OK DEC=")); Serial.print(a);
    Serial.print(F(" HEX=0x")); Serial.println(a, HEX);
    return;
  } else if (op == F("BIN")) {
    Serial.print(F("OK DEC=")); Serial.print(a);
    Serial.print(F(" BIN=0b")); Serial.println(a, BIN);
    return;
  } else {
    Serial.println(F("ERR BIT op"));
    return;
  }

  lastAns = (double)r;
  Serial.print(F("OK BIT="));
  Serial.print(r);
  Serial.print(F(" (0x"));
  Serial.print(r, HEX);
  Serial.println(F(")"));
}

void handleSeq(String rest) {
  rest.trim();
  int sp = rest.indexOf(' ');
  String kind = (sp == -1) ? rest : rest.substring(0, sp);
  int n = (sp == -1) ? 5 : rest.substring(sp + 1).toInt();
  kind.toUpperCase();
  if (n < 1) n = 1;
  if (n > 20) n = 20;

  Serial.print(F("OK SEQ "));
  Serial.print(kind);
  Serial.print(F(": "));

  if (kind == F("SUM1N")) {
    long s = (long)n * (n + 1) / 2;
    Serial.println(s);
    lastAns = (double)s;
  } else if (kind == F("SQUARE")) {
    for (int i = 1; i <= n; i++) {
      Serial.print((long)i * i);
      if (i < n) Serial.print(',');
    }
    Serial.println();
  } else if (kind == F("FIBO")) {
    long a = 0, b = 1;
    for (int i = 0; i < n; i++) {
      Serial.print(a);
      if (i < n - 1) Serial.print(',');
      long t = a + b; a = b; b = t;
    }
    Serial.println();
  } else {
    Serial.println(F("ERR SEQ tip"));
  }
}

void handleLine(String raw) {
  raw.trim();
  if (raw.length() == 0) return;

  String upCheck = raw;
  upCheck.toUpperCase();
  if (!upCheck.startsWith(F("SYS")) && !upCheck.startsWith(F("RAM"))) {
    cmdCount++;
  }

  int sp1 = raw.indexOf(' ');
  String cmd = (sp1 == -1) ? raw : raw.substring(0, sp1);
  String rest = (sp1 == -1) ? "" : raw.substring(sp1 + 1);
  rest.trim();
  cmd.toUpperCase();

  if (cmd == F("T_START")) {
    tetrisStart();
    return;
  } else if (cmd == F("T_NEXT")) {
    tetrisNextPiece();
    return;
  } else if (cmd == F("T_STAT")) {
    int spA = rest.indexOf(' ');
    unsigned int sc = (spA == -1) ? (unsigned int)rest.toInt() : (unsigned int)rest.substring(0, spA).toInt();
    unsigned int ln = (spA == -1) ? 0 : (unsigned int)rest.substring(spA + 1).toInt();
    tetrisReport(sc, ln);
    return;
  } else if (cmd == F("T_STOP")) {
    tetrisActive = false;
    Serial.println(F("TETRIS STOPPED"));
    return;
  } else if (cmd == F("APP_OPEN")) {
    appOpen(rest.length() > 0 ? rest.c_str() : "app");
    return;
  } else if (cmd == F("APP_CLOSE")) {
    appClose((uint8_t)rest.toInt());
    return;
  }

  if (raw.startsWith(F("EXEC ")) || raw.startsWith(F("exec "))) {
    execArduinoStatement(raw.substring(5));
    return;
  }

  int openP = raw.indexOf('(');
  if (openP > 0 && raw.indexOf(' ') == -1) {
    execArduinoStatement(raw);
    return;
  }

  if (cmd == F("SYS") || cmd == F("RAM")) {
    sendSysStatus();
  } else if (cmd == F("PING")) {
    Serial.println(F("OK PONG"));
  } else if (cmd == F("INFO")) {
    Serial.println(F("OK UNO_OS_V9 | SRAM_APPS=6x128B | TETRIS_ENGINE"));
  } else if (cmd == F("CALC")) {
    handleCalc(rest);
  } else if (cmd == F("CONV")) {
    handleConv(rest);
  } else if (cmd == F("BIT")) {
    handleBit(rest);
  } else if (cmd == F("SEQ")) {
    handleSeq(rest);
  } else if (cmd == F("LS")) {
    Serial.println(F("BEGIN_LS"));
    char nb[NAME_LEN], db[DATA_LEN];
    int c = 0;
    for (uint8_t i = 0; i < DISK_SLOTS; i++) {
      if (isSlotUsed(i)) {
        readSlotName(i, nb);
        readSlotData(i, db);
        if (isDirData(db)) {
          Serial.print(F("DIR\t0\t"));
          Serial.println(nb);
        } else {
          Serial.print(F("FILE\t"));
          Serial.print(strlen(db));
          Serial.print('\t');
          Serial.println(nb);
        }
        c++;
      }
    }
    if (c == 0) Serial.println(F("(bos)"));
    Serial.println(F("END_LS"));
  } else if (cmd == F("MKDIR")) {
    if (rest.length() == 0 || strlen(rest.c_str()) >= NAME_LEN) {
      Serial.println(F("ERR Klasor adi max 9"));
      return;
    }
    if (findEntry(rest.c_str()) >= 0) {
      Serial.println(F("OK Klasor zaten var"));
      return;
    }
    int slot = findFreeSlot();
    if (slot < 0) {
      Serial.println(F("ERR Disk dolu"));
      return;
    }
    writeSlotName(slot, rest.c_str());
    writeSlotData(slot, "DIR:");
    Serial.print(F("OK Klasor olusturuldu: "));
    Serial.println(rest);
  } else if (cmd == F("CAT")) {
    int idx = findEntry(rest.c_str());
    if (idx < 0) { Serial.println(F("ERR Dosya yok")); return; }
    char db[DATA_LEN];
    readSlotData(idx, db);
    if (isDirData(db)) { Serial.println(F("ERR Bu bir klasor")); return; }
    Serial.println(F("BEGIN_CAT"));
    Serial.println(db);
    Serial.println(F("END_CAT"));
  } else if (cmd == F("WRITE")) {
    int sp2 = rest.indexOf(' ');
    if (sp2 == -1) { Serial.println(F("ERR WRITE <ad> <icerik>")); return; }
    String fn = rest.substring(0, sp2);
    String ct = rest.substring(sp2 + 1);
    if (ct.startsWith("DIR:")) ct = " " + ct;
    if (strlen(fn.c_str()) == 0 || strlen(fn.c_str()) >= NAME_LEN) { Serial.println(F("ERR Ad max 9")); return; }
    int idx = findEntry(fn.c_str());
    if (idx < 0) {
      idx = findFreeSlot();
      if (idx < 0) { Serial.println(F("ERR Disk dolu")); return; }
      writeSlotName(idx, fn.c_str());
    }
    writeSlotData(idx, ct.c_str());
    Serial.print(F("OK Kaydedildi: ")); Serial.println(fn);
  } else if (cmd == F("RM")) {
    int idx = findEntry(rest.c_str());
    if (idx < 0) { Serial.println(F("ERR Oge yok")); return; }
    writeSlotName(idx, "");
    writeSlotData(idx, "");
    Serial.print(F("OK Silindi: ")); Serial.println(rest);
  } else {
    Serial.println(F("ERR Bilinmeyen komut"));
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(300);
  for (uint8_t i = 0; i < MAX_APPS; i++) {
    appPool[i].active = false;
    appPool[i].id = 0;
    appPool[i].name[0] = '\0';
  }
  windowStartUs = micros();
  while (!Serial) {}
  Serial.println(F("OK UNO_OS_V9_READY"));
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    handleLine(line);
  }
  stepApps();
}
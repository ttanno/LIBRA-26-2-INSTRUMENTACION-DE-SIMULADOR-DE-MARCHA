/*
 * test_diag_i2c (2026-12-03): diagnostico de los dos buses I2C del montaje.
 *
 * Motivo: en el log del 2026-12-03 fallan a la vez Wire (2x VL53L1X) y Wire1
 * (BNO055 de reemplazo, 0x29) mientras el HX711 sigue bien. Antes de tocar
 * test_integracion_sensores.ino hay que saber si las lineas estan en bajo,
 * si les falta pull-up, si el bus queda colgado y quien responde en cada bus.
 *
 * Pines (como en test_integracion_sensores.ino):
 *   Wire  (ToF):    SDA=GPIO21 SCL=GPIO22, XSHUT ToF1=GPIO25, ToF2=GPIO26
 *   Wire1 (BNO055): SDA=GPIO17 SCL=GPIO16, direccion 0x29
 *
 * Que hace:
 *   Arranque (una sola vez):
 *     - Nivel en reposo de SDA/SCL de ambos buses, sin pull-up interno y con
 *       pull-up interno, antes de cualquier Wire.begin.
 *     - Recuperacion de bus (9 pulsos en SCL + STOP) en el bus que tenga SDA
 *       en bajo; informa si SDA se libera.
 *     - Escaneo completo de Wire1 (0x08-0x77). Solo aqui: el escaneo saca al
 *       BNO055 del modo NDOF (documentado en test_integracion_sensores.ino).
 *   Cada 2 s:
 *     - Nivel en reposo de los cuatro pines (Wire y Wire1).
 *     - Wire: recuperacion si SDA esta en bajo; escaneo con XSHUT en 4
 *       combinaciones (ambos LOW, solo ToF1, solo ToF2, ambos HIGH). Tras
 *       levantar XSHUT los ToF vuelven a 0x29 (setAddress no se guarda).
 *     - Wire1: lectura normal del registro CHIP_ID (0x00, debe ser 0xA0) en
 *       0x29, sin escanear.
 *   Todo sale en lineas '#' legibles por el Monitor Serie a 115200.
 */
#include <Wire.h>

const int W0_SDA = 21, W0_SCL = 22;   // Wire  -> ToF
const int W1_SDA = 17, W1_SCL = 16;   // Wire1 -> BNO055
const int XSHUT1 = 25, XSHUT2 = 26;   // ToF1, ToF2
const uint8_t DIR_BNO = 0x29;
const uint32_t I2C_HZ = 100000;
const uint16_t I2C_TIMEOUT_MS = 20;

uint32_t ciclo = 0;

// Nivel de un pin: sin pull-up interno y con pull-up interno (~45 kOhm).
void nivelPin(const char* nombre, int pin) {
  pinMode(pin, INPUT);
  delayMicroseconds(200);
  int sinPU = digitalRead(pin);
  pinMode(pin, INPUT_PULLUP);
  delayMicroseconds(200);
  int conPU = digitalRead(pin);
  pinMode(pin, INPUT);
  Serial.printf("%s(GPIO%d) sin_pullup=%d con_pullup=%d  ", nombre, pin, sinPU, conPU);
}

void niveles(const char* bus, int sda, int scl) {
  Serial.printf("# NIVEL %s: ", bus);
  nivelPin("SDA", sda);
  nivelPin("SCL", scl);
  Serial.println();
}

// 9 pulsos en SCL (open drain) y condicion STOP. Devuelve el nivel final de SDA.
int recuperarBus(const char* bus, int sda, int scl) {
  pinMode(sda, INPUT);
  int antes = digitalRead(sda);
  pinMode(scl, OUTPUT_OPEN_DRAIN);
  digitalWrite(scl, HIGH);
  delayMicroseconds(10);
  for (int i = 0; i < 9; i++) {
    digitalWrite(scl, LOW);  delayMicroseconds(10);
    digitalWrite(scl, HIGH); delayMicroseconds(10);
    if (digitalRead(sda)) break;
  }
  // STOP: SDA baja con SCL alto y luego sube
  pinMode(sda, OUTPUT_OPEN_DRAIN);
  digitalWrite(sda, LOW);  delayMicroseconds(10);
  digitalWrite(scl, HIGH); delayMicroseconds(10);
  digitalWrite(sda, HIGH); delayMicroseconds(10);
  pinMode(sda, INPUT);
  pinMode(scl, INPUT);
  int despues = digitalRead(sda);
  Serial.printf("# RECUPERACION %s: SDA antes=%d despues=%d -> %s\n", bus, antes, despues,
                despues ? "SDA LIBRE" : "SDA SIGUE EN BAJO");
  return despues;
}

void escanear(TwoWire& w, int sda, int scl, const char* etiqueta) {
  w.begin(sda, scl, I2C_HZ);
  w.setTimeOut(I2C_TIMEOUT_MS);
  Serial.printf("# ESCANEO %s:", etiqueta);
  int n = 0;
  uint32_t t0 = millis();
  for (uint8_t d = 0x08; d <= 0x77; d++) {
    w.beginTransmission(d);
    if (w.endTransmission() == 0) { Serial.printf(" 0x%02X", d); n++; }
  }
  if (n == 0) Serial.print(" (ninguno)");
  Serial.printf("  [%lu ms]\n", (unsigned long)(millis() - t0));
  w.end();
  pinMode(sda, INPUT);
  pinMode(scl, INPUT);
}

void xshut(int a, int b) {
  digitalWrite(XSHUT1, a);
  digitalWrite(XSHUT2, b);
  delay(10);  // el VL53L1X arranca en ~1.2 ms tras subir XSHUT
}

void chipIdBNO() {
  Wire1.begin(W1_SDA, W1_SCL, I2C_HZ);
  Wire1.setTimeOut(I2C_TIMEOUT_MS);
  Wire1.beginTransmission(DIR_BNO);
  Wire1.write((uint8_t)0x00);
  uint8_t e = Wire1.endTransmission(false);
  int id = -1;
  if (e == 0 && Wire1.requestFrom(DIR_BNO, (uint8_t)1) == 1) id = Wire1.read();
  if (id < 0)
    Serial.printf("# BNO055 0x%02X CHIP_ID: SIN RESPUESTA (endTransmission=%u)\n", DIR_BNO, e);
  else
    Serial.printf("# BNO055 0x%02X CHIP_ID=0x%02X -> %s\n", DIR_BNO, id,
                  id == 0xA0 ? "OK" : "INESPERADO (debe ser 0xA0)");
  Wire1.end();
  pinMode(W1_SDA, INPUT);
  pinMode(W1_SCL, INPUT);
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("# === test_diag_i2c (2026-12-03) ===");
  Serial.println("# NIVEL: 1 = linea en alto. sin_pullup=0 -> linea en bajo o sin pull-up externo.");

  // Niveles antes de tocar XSHUT ni Wire.begin (XSHUT queda como esta tras el reset)
  Serial.println("# --- ARRANQUE: niveles antes de cualquier Wire.begin ---");
  niveles("Wire (ToF)", W0_SDA, W0_SCL);
  niveles("Wire1 (BNO)", W1_SDA, W1_SCL);

  pinMode(XSHUT1, OUTPUT);
  pinMode(XSHUT2, OUTPUT);
  xshut(HIGH, HIGH);

  pinMode(W1_SDA, INPUT);
  if (!digitalRead(W1_SDA)) recuperarBus("Wire1 (BNO)", W1_SDA, W1_SCL);
  escanear(Wire1, W1_SDA, W1_SCL, "Wire1 (BNO) [solo en el arranque]");
  Serial.println("# --- fin del arranque; desde aqui se repite cada 2 s ---");
}

void loop() {
  ciclo++;
  Serial.printf("# ===== ciclo %lu  t=%lu ms =====\n", (unsigned long)ciclo, (unsigned long)millis());

  xshut(HIGH, HIGH);
  niveles("Wire (ToF)", W0_SDA, W0_SCL);
  niveles("Wire1 (BNO)", W1_SDA, W1_SCL);

  pinMode(W0_SDA, INPUT);
  if (!digitalRead(W0_SDA)) recuperarBus("Wire (ToF)", W0_SDA, W0_SCL);

  xshut(LOW, LOW);   escanear(Wire, W0_SDA, W0_SCL, "Wire XSHUT ambos LOW  (esperado: ninguno)");
  xshut(HIGH, LOW);  escanear(Wire, W0_SDA, W0_SCL, "Wire solo ToF1        (esperado: 0x29)");
  xshut(LOW, HIGH);  escanear(Wire, W0_SDA, W0_SCL, "Wire solo ToF2        (esperado: 0x29)");
  xshut(HIGH, HIGH); escanear(Wire, W0_SDA, W0_SCL, "Wire ambos HIGH       (esperado: 0x29)");

  chipIdBNO();
  delay(2000);
}

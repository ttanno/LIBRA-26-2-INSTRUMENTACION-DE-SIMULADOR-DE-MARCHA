/*
 * T-ToF4 -- Interferencia entre los dos VL53L1X (ESP32)
 * Plan: Reportes-Semanales/S12/Resumen-Semana12.md (tabla de pruebas ToF).
 *
 * Mide el mismo objetivo con un solo sensor activo y con los dos activos,
 * cambiando de modo por Serial sin volver a cargar el sketch. Basado en
 * test_tof.ino (mismo cableado y secuencia de direcciones), que no se toca.
 *
 *   Senal                ESP32      Notas (Firmware/PCB_placa_superior_PINOUT.md)
 *   I2C SDA (compartido) GPIO21     Wire
 *   I2C SCL (compartido) GPIO22     Wire
 *   SHUT ToF1 (U3)       GPIO25     activo en bajo; ToF1 se reasigna a 0x30
 *   SHUT ToF2 (U2)       GPIO26     activo en bajo; ToF2 queda en 0x29
 *
 * Timing igual que T-INT2 (P-19, test_integracion_sensores.ino): modo Long,
 * budget 50 ms, periodo entre mediciones 100 ms, I2C 100 kHz. Lectura sin
 * bloqueo: dataReady() cada 5 ms y read(false) solo cuando hay dato.
 *
 * Comandos por Serial (una letra + Enter):
 *   '1' -> solo ToF1 (ToF2 en SHUT bajo)
 *   '2' -> solo ToF2 (ToF1 en SHUT bajo)
 *   'b' -> ambos
 *   'i' -> reimprime CONFIG y el modo actual
 * En cada cambio de modo se apagan los dos (SHUT bajo) y se repite la
 * secuencia de test_tof.ino: primero ToF1 -> 0x30, despues se libera ToF2
 * (0x29). En modo '2' ToF1 sigue en SHUT y ToF2 arranca solo en 0x29.
 *
 * Salida CSV (115200 baudios), una linea por medicion nueva de un sensor:
 *   t_us,modo,dist1_mm,status1,dist2_mm,status2
 * Solo se llenan las columnas del sensor que acaba de medir; las del otro
 * quedan vacias (siempre vacias si esta apagado). status = range_status de
 * la libreria Pololu (0 = RangeValid).
 * Lineas que empiezan con '#': "# CONFIG ...", "# MODO x", "# INIT ...",
 * "# E sensor motivo detalle" (error I2C o sin datos > 500 ms).
 *
 * Libreria: "VL53L1X" de Pololu. Core ESP32 3.3.12.
 */

#include <Wire.h>
#include <VL53L1X.h>

#define PIN_I2C_SDA   21
#define PIN_I2C_SCL   22
#define PIN_SHUT_TOF1 25  // U3
#define PIN_SHUT_TOF2 26  // U2

const uint32_t SERIAL_BAUD     = 115200;
const uint32_t I2C_WIRE_HZ     = 100000;   // igual que P-19
const uint8_t  DIRECCION_TOF1  = 0x30;
const uint32_t TOF_BUDGET_US   = 50000;    // igual que P-19
const uint32_t TOF_PERIODO_MS  = 100;      // igual que P-19
const uint32_t TOF_POLL_MS     = 5;
const uint32_t TIMEOUT_SIN_DATOS_MS = 500;

VL53L1X tof1;
VL53L1X tof2;

char modo = 'b';
bool activo1 = false, activo2 = false;
uint32_t ultimo_ms[2] = {0, 0};
bool sinDatos[2] = {false, false};
uint32_t proximoPoll_ms = 0;

void imprimirConfig() {
  Serial.printf("# CONFIG baud=%lu tof_periodo_ms=%lu tof_budget_us=%lu i2c_wire_hz=%lu modo_distancia=Long\n",
                (unsigned long)SERIAL_BAUD, (unsigned long)TOF_PERIODO_MS,
                (unsigned long)TOF_BUDGET_US, (unsigned long)I2C_WIRE_HZ);
  Serial.println("# FORMATO t_us,modo,dist1_mm,status1,dist2_mm,status2");
}

bool arrancar(VL53L1X& tof) {
  tof.setDistanceMode(VL53L1X::Long);
  tof.setMeasurementTimingBudget(TOF_BUDGET_US);
  tof.startContinuous(TOF_PERIODO_MS);
  return tof.last_status == 0;
}

// Apaga los dos y enciende los que pide el modo, en el orden de test_tof.ino.
void aplicarModo(char m) {
  if (activo1) tof1.stopContinuous();
  if (activo2) tof2.stopContinuous();
  digitalWrite(PIN_SHUT_TOF1, LOW);
  digitalWrite(PIN_SHUT_TOF2, LOW);
  activo1 = activo2 = false;
  delay(10);

  // Tras el reset los dos vuelven a 0x29: objetos nuevos con la direccion de fabrica.
  tof1 = VL53L1X();
  tof2 = VL53L1X();
  tof1.setBus(&Wire);
  tof2.setBus(&Wire);
  tof1.setTimeout(500);
  tof2.setTimeout(500);

  bool quiere1 = (m == '1' || m == 'b');
  bool quiere2 = (m == '2' || m == 'b');
  bool ok1 = false, ok2 = false;

  if (quiere1) {                       // ToF1 primero -> 0x30
    digitalWrite(PIN_SHUT_TOF1, HIGH);
    delay(10);
    if (tof1.init()) {
      tof1.setAddress(DIRECCION_TOF1);
      ok1 = arrancar(tof1);
    }
  }
  if (quiere2) {                       // ToF2 despues, en 0x29
    digitalWrite(PIN_SHUT_TOF2, HIGH);
    delay(10);
    if (tof2.init()) ok2 = arrancar(tof2);
  }
  activo1 = ok1;
  activo2 = ok2;
  modo = m;
  uint32_t ahora = millis();
  ultimo_ms[0] = ultimo_ms[1] = ahora;
  sinDatos[0] = sinDatos[1] = false;

  Serial.printf("# MODO %c\n", m);
  Serial.printf("# INIT ToF1=%s ToF2=%s\n",
                quiere1 ? (ok1 ? "OK" : "FALLA") : "SHUT",
                quiere2 ? (ok2 ? "OK" : "FALLA") : "SHUT");
}

void leerUnToF(VL53L1X& tof, int i) {
  uint32_t ahora = millis();
  bool listo = tof.dataReady();
  if (tof.last_status != 0) {
    Serial.printf("# E ToF%d i2c %d\n", i + 1, tof.last_status);
    return;
  }
  if (listo) {
    uint32_t t = micros();
    uint16_t d = tof.read(false);
    if (tof.last_status != 0) {
      Serial.printf("# E ToF%d i2c %d\n", i + 1, tof.last_status);
      return;
    }
    uint8_t st = (uint8_t)tof.ranging_data.range_status;
    ultimo_ms[i] = ahora;
    sinDatos[i] = false;
    if (i == 0) Serial.printf("%lu,%c,%u,%u,,\n", (unsigned long)t, modo, d, st);
    else        Serial.printf("%lu,%c,,,%u,%u\n", (unsigned long)t, modo, d, st);
  } else if (!sinDatos[i] && (ahora - ultimo_ms[i]) > TIMEOUT_SIN_DATOS_MS) {
    sinDatos[i] = true;
    Serial.printf("# E ToF%d sin_datos %lu\n", i + 1, (unsigned long)(ahora - ultimo_ms[i]));
  }
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  while (!Serial) delay(10);
  Serial.println("# === T-ToF4 Interferencia entre los dos VL53L1X ===");
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(I2C_WIRE_HZ);
  pinMode(PIN_SHUT_TOF1, OUTPUT);
  pinMode(PIN_SHUT_TOF2, OUTPUT);
  imprimirConfig();
  aplicarModo('b');
  Serial.println("# LISTO (comandos: 1 = solo ToF1, 2 = solo ToF2, b = ambos, i = info)");
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '1' || c == '2' || c == 'b' || c == 'B') aplicarModo(c == 'B' ? 'b' : c);
    else if (c == 'i' || c == 'I') { imprimirConfig(); Serial.printf("# MODO %c\n", modo); }
  }
  uint32_t ahora = millis();
  if ((int32_t)(ahora - proximoPoll_ms) >= 0) {
    proximoPoll_ms = ahora + TOF_POLL_MS;
    if (activo1) leerUnToF(tof1, 0);
    if (activo2) leerUnToF(tof2, 1);
  }
}

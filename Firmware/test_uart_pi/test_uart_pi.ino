/*
 * test_uart_pi: prueba de enlace UART ESP32 -> Raspberry Pi 5 (UART4).
 *   - Serial2: RX=GPIO18, TX=GPIO19, 115200 8N1.
 *   - Cada 500 ms manda por TX: "HOLA_PI desde ESP32 n=<n> t=<ms> ms".
 *   - Lo que llega por RX se informa por USB:
 *       "RX ECO ..."   = su propio mensaje (GPIO18 unido a GPIO19)
 *       "RX <- Pi ..." = cualquier otra linea (la Pi contesto)
 *   - Cada 5 s, resumen por USB: enviados, ecos, lineas de la Pi.
 *   - GPIO19 con la menor fuerza de salida (GPIO_DRIVE_CAP_0) por si el TX
 *     quedara unido a otra salida.
 * En la Pi (con dtoverlay=uart4-pi5):
 *   stty -F /dev/ttyAMA4 115200 raw -echo ; cat /dev/ttyAMA4
 */
#include "driver/gpio.h"

const int PIN_RX = 18;
const int PIN_TX = 19;
HardwareSerial PiSerial(2);

uint32_t enviados = 0, ecos = 0, deLaPi = 0;
uint32_t proximoEnvio = 0, proximoResumen = 0;
String rx;

void setup() {
  Serial.begin(115200);
  PiSerial.begin(115200, SERIAL_8N1, PIN_RX, PIN_TX);
  gpio_set_drive_capability((gpio_num_t)PIN_TX, GPIO_DRIVE_CAP_0);
  Serial.println("# test_uart_pi: TX=GPIO19 RX=GPIO18 115200, mensaje cada 500 ms");
}

void loop() {
  uint32_t ahora = millis();
  if ((int32_t)(ahora - proximoEnvio) >= 0) {
    proximoEnvio = ahora + 500;
    enviados++;
    PiSerial.printf("HOLA_PI desde ESP32 n=%lu t=%lu ms\n",
                    (unsigned long)enviados, (unsigned long)ahora);
  }
  while (PiSerial.available()) {
    char c = PiSerial.read();
    if (c == '\n') {
      rx.trim();
      if (rx.length()) {
        if (rx.startsWith("HOLA_PI")) {
          ecos++;
          Serial.printf("RX ECO (GPIO18 unido a GPIO19): %s\n", rx.c_str());
        } else {
          deLaPi++;
          Serial.printf("RX <- Pi: %s\n", rx.c_str());
        }
      }
      rx = "";
    } else if (c != '\r' && rx.length() < 200) {
      rx += c;
    }
  }
  if ((int32_t)(ahora - proximoResumen) >= 0) {
    proximoResumen = ahora + 5000;
    Serial.printf("RESUMEN enviados=%lu ecos=%lu lineas_de_la_Pi=%lu\n",
                  (unsigned long)enviados, (unsigned long)ecos, (unsigned long)deLaPi);
  }
}

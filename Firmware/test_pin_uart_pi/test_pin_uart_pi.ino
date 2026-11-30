/*
 * test_pin_uart_pi: identifica el cableado ESP32 <-> Raspberry Pi 5 (UART4)
 * antes de activar uart4-pi5.
 *   - GPIO19 (sera TX del ESP32) alterna HIGH/LOW cada 1 s.
 *   - GPIO18 (sera RX) queda como entrada, sin manejar la linea.
 * En la Pi: pinctrl set 12,13 ip pn ; watch -n 0.2 pinctrl get 12,13
 * El pin de la Pi que alterna debe ser GPIO13 (pin fisico 33).
 * Por USB (115200) imprime el estado de GPIO19 y lo que lee en GPIO18.
 */
const int PIN_TX = 19;
const int PIN_RX = 18;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_TX, OUTPUT);
  pinMode(PIN_RX, INPUT);
  Serial.println("# test_pin_uart_pi: GPIO19 alterna cada 1 s, GPIO18 entrada");
}

void loop() {
  static bool nivel = false;
  nivel = !nivel;
  digitalWrite(PIN_TX, nivel ? HIGH : LOW);
  // GPIO18 se lee con pull-down y con pull-up internos: si sigue a GPIO19
  // en ambos casos, hay una conexion real (puente o cable) entre los dos.
  pinMode(PIN_RX, INPUT_PULLDOWN); delay(5); int conPD = digitalRead(PIN_RX);
  pinMode(PIN_RX, INPUT_PULLUP);   delay(5); int conPU = digitalRead(PIN_RX);
  pinMode(PIN_RX, INPUT);
  Serial.printf("GPIO19=%s  GPIO18 con pull-down=%s con pull-up=%s\n", nivel ? "HIGH" : "LOW",
                conPD ? "HIGH" : "LOW", conPU ? "HIGH" : "LOW");
  delay(1000);
}

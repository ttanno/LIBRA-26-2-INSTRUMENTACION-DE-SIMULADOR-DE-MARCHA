/*
 * test_buscar_bno055: prueba pares de GPIO como SDA/SCL y busca dispositivos
 * I2C en 0x28 y 0x29 (BNO055; un VL53L1X sin direccion asignada tambien
 * responde en 0x29). Para encontrar en que pines quedo conectado el BNO055.
 * Repite el barrido cada 10 s.
 */
#include <Wire.h>

const int PINES[] = {2, 4, 5, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27};
const int N = sizeof(PINES) / sizeof(PINES[0]);

void setup() {
  Serial.begin(115200);
  delay(500);
}

void loop() {
  Serial.println("# BARRIDO inicio");
  int hallados = 0;
  for (int i = 0; i < N; i++) {
    for (int j = 0; j < N; j++) {
      if (i == j) continue;
      int sda = PINES[i], scl = PINES[j];
      Wire.begin(sda, scl, 100000);
      Wire.setTimeOut(20);
      for (uint8_t dir = 0x28; dir <= 0x29; dir++) {
        Wire.beginTransmission(dir);
        if (Wire.endTransmission() == 0) {
          Serial.printf("HALLADO dir=0x%02X SDA=GPIO%d SCL=GPIO%d\n", dir, sda, scl);
          hallados++;
        }
      }
      Wire.end();
      pinMode(sda, INPUT);
      pinMode(scl, INPUT);
    }
  }
  Serial.printf("# BARRIDO fin hallados=%d\n", hallados);
  delay(10000);
}

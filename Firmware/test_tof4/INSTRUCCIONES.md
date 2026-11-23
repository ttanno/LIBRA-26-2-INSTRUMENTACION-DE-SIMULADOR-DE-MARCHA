# T-ToF4 — Interferencia entre los dos VL53L1X

Prueba del plan de la S12 (`Reportes-Semanales/S12/Resumen-Semana12.md`): mismo objetivo medido con un solo sensor activo y con los dos activos. Criterio: sin cambio significativo en media ni en desviación de cada sensor.

## 1. Firmware

`test_tof4.ino` parte de `../test_tof/test_tof.ino`, que queda sin cambios. Usa el mismo cableado: `Wire` en GPIO21/22, SHUT en GPIO25 (ToF1 → 0x30) y GPIO26 (ToF2 = 0x29). El timing es el de T-INT2 (P-19): modo Long, budget 50 ms, período 100 ms, I2C 100 kHz, lectura sin bloqueo (`dataReady()` cada 5 ms).

Comandos por Serial: `1` deja solo el ToF1, `2` solo el ToF2, `b` los dos, `i` muestra la configuración. En cada cambio se apagan los dos (SHUT bajo) y se repite la secuencia de direcciones: primero ToF1 → 0x30 y después se libera el ToF2. El sensor que no se usa queda en SHUT.

Salida: `t_us,modo,dist1_mm,status1,dist2_mm,status2`, una línea por medición nueva de un sensor. Las columnas del otro sensor quedan vacías. Las líneas `# MODO x`, `# INIT ...` y `# E ...` marcan cambios y errores.

Cargar (core ESP32 3.3.12, librería VL53L1X de Pololu), con el visor u otro programa cerrado:

```
"%LOCALAPPDATA%\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe" compile --fqbn esp32:esp32:esp32 -u -p COM7 Firmware/test_tof4
```

## 2. Registro

```
cd Firmware/test_tof4
py tof4.py --port COM7 --temp 22.5 --nota "panel de madera, caja sobre MDF"
```

Son 9 tomas (3 por condición) en orden aleatorio, con la semilla guardada en `_config.txt`. Cada toma dura 22 s y se descartan los 2 primeros. Antes de cada toma el script pide Enter: revisa que nada se haya movido. Con `q` se sale. Los datos van a `Evidencias/pruebas-tof-S14/tof4_<fecha>_*`.

## 3. Análisis

```
py tof4.py --analizar ../../Evidencias/pruebas-tof-S14/tof4_<fecha>
```

Genera `_resumen.md` y `_graficas.png`. Los umbrales están al inicio de `tof4.py`:

- |Δmedia| < máx(2 mm, 2·s entre tomas);
- std(ambos)/std(solo) < 1.5;
- IC 95 % de Welch sobre las medias por toma (n = 3), no sobre las lecturas individuales, porque están autocorrelacionadas.


---

# T-ToF1 — Exactitud estática en el simulador (`tof1.py`)

Mismo firmware (`test_tof4.ino`, modo `b`, los dos activos). Se lleva un eje del simulador a varias posiciones (3 repeticiones por punto, orden aleatorio) y en cada toma se anota la referencia; se registran 22 s y se descartan los 2 primeros. ToF1 ↔ eje X, ToF2 ↔ eje Y.

**Antes:** galleta encendida ≥ 4 min (P-37: el ToF1 sube ~1.5 mm en los primeros 2 min). Decide la referencia:

- `--ref relativa`: posición del eje desde un cero fijo (vernier contra un tope, o la posición comandada si no hay otra). Da la ganancia y la lectura en el cero del eje.
- `--ref absoluta`: distancia cara del chip → objetivo medida con vernier en cada punto. Da además el sesgo absoluto.

```
cd Firmware/test_tof4
py tof1.py --eje X --puntos 0,20,40,60,80,100 --ref relativa --encendida-min 5 --nota "vernier desde el tope del carro"
py tof1.py --eje Y --puntos 0,10,20,30,40,50 --ref relativa --encendida-min 5 --nota "..."
```

En cada toma el script dice a qué punto llevar el eje y pide la lectura de la referencia (Enter = nominal). Al final de la toma pide otra lectura para comprobar que el eje no se movió (`r` repite la toma). Con `q` se sale, y la sesión se retoma con `--seguir <ruta>/tof1_<fecha>`. Datos en `Evidencias/pruebas-tof-S15/`.

Análisis:

```
py tof1.py --analizar ../../Evidencias/pruebas-tof-S15/tof1_<fecha>
```

Recta medido = a·ref + b sobre las medias por toma, tabla por punto (sesgo, repetibilidad, ruido, error tras corregir) y criterio del plan de la S12: error tras la corrección ≤ ±2 mm. También informa cuánto cambia el otro ToF al mover el eje (en P-20 el ToF2 dio +28 % en Y: revisar geometría).

**Con huincha en el simulador (S15):** referencia = lectura de la huincha − (32.8 + 3.4 + 24.18) = lectura − 60.38 mm. Se escribe solo la lectura de la huincha y el script hace la resta (queda guardada la lectura y la referencia):

```
py tof1.py --eje X --puntos 0,20,40,60,80,100 --ref absoluta --resta-mm 60.38 --resta-detalle "32.8+3.4+24.18" --encendida-min 5
```

**Si desconectas la galleta a mitad de la sesión:** sal con `q` (o, si el script se cae al perder el puerto, lo ya registrado queda guardado), reconecta y sigue con
`py tof1.py --seguir ../../Evidencias/pruebas-tof-S15/tof1_<fecha> --encendida-min 0`. El script espera 4 min mostrando las lecturas y anota la espera en `_config.txt` y en `_raw.log`.

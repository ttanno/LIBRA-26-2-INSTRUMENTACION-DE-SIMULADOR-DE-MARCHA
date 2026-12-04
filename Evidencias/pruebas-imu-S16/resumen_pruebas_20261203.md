# Pruebas del 2026-12-03 (tarde): IMU vs ángulo, T-ToF6 y marcha en el aire

ESP32 de sensores en la laptop (COM7), firmware `test_integracion_sensores` `98a8656`, BNO055 de reemplazo en 0x29.
Grabación con `grabar_imu_continuo.py` (`7c77f24`), sin reiniciar el ESP32. Horas de la laptop; las de la Pi
(logs en `simulador-marcha-control/ales/datos/`) coinciden a < 1 s. Motores movidos por la Pi (scripts de `ales/`), con Luis presente.

## 1. IMU (roll) vs ángulo K

| Archivo | Prueba | Estado |
|---|---|---|
| `imu_vs_angulo_20261203_*` | r1: 8 tramos desde −6.5° (17:10–17:19) | **Tramos 1–4 válidos. DESCARTADO desde 17:14:48** (tramos 5–8): el módulo del IMU se movió en su montaje (pitch 178.5 → 175.1° en 0.3 s, roll salta ~−1°) |
| `imu_vs_angulo_20261203_r2_*` | r2: giro de comprobación +5° (17:32:06) + 8 tramos de 25 s desde +5.3° (inclinómetro) | Válido. IMU = 0.968·ordenado − 1.33°, residuos ≤ 0.3° |
| `imu_vs_angulo_20261203_r3_*` | r3: 8 tramos de 40 s con inclinómetro | Válido salvo **tramo 3 (+10°) DESCARTADO**: inclinómetro anotado 8 (lectura dudosa; repetido en r4) |
| `imu_vs_angulo_20261203_r4_tramo10_*` | r4: repetición de +5 / +10 / 0 con inclinómetro | Válido |

Inclinómetro (r2 giro de comprobación): +0.8 → +5.3; IMU −1.06 → +3.81.
Inclinómetro r3 (tramo 1–8): 0.1, 5.4, 8 (descartado), 0.6, −4.3, −9.3, −14.5, 0.3. r4: 5.1, 10.2, 0.5.

**Correlación IMU vs inclinómetro** (10 puntos: r3 sin tramo 3 + r4, −14.5 a +10.2°):
IMU = **0.986 · incl − 1.61°**, R² 0.9988, residuos rms 0.23°, máx 0.40°.
El offset −1.6° viene del montaje tras el movimiento del módulo (antes, a −5°, IMU −5.06 vs inclinómetro −5): hay que volver a tomar el cero.
Inclinómetro vs ordenado: pendiente 0.925 → la mecánica de K gira ~5–7 % menos de lo ordenado (revisar `pasos_por_grado` con Luis).
Retorno a 0° desde −15°: ~0.4–1° más abajo (juego mecánico).

## 2. T-ToF6, seguimiento de los ToF (`tof_trayectoria_20261203_*`, 18:00–18:03)

Escalones de 10 s, mediana con corrección P-43 (ToF1) / P-44 (ToF2), desde la referencia:

| Ordenado | X +25 | +50 | +75 | +100 | +50 | 0 | Y +10 | +20 | +30 | 0 |
|---|---|---|---|---|---|---|---|---|---|---|
| Medido (mm) | 24.7 | 50.5 | 73.3 | 99.0 | 49.5 | 0.0 | 10.8 | 20.7 | 30.5 | 0.0 |

Error ≤ 1.7 mm, eje cruzado ≤ 1 mm, vaivén continuo X 0–100 mm: ToF1 recorre 99.0 mm. El +8 % (X) y +28 % (Y) de P-20 no se reproducen.
Sin referencia de huincha. ToF1 trabajó a 458–557 mm, fuera del rango validado de P-43 (290–445 mm).

## 3. Marcha en el aire, apoyo talla 174 montaje 31, ×30 (`trayectoria_apoyo_20261203_*`, 18:10–18:28)

4 apoyos (inicios Pi 18:22:04.7, 18:24:24.0, 18:24:57.0, 18:27:08.6 — este último grabado en video). X +31.0 cm, K 11.59 → −37.55° ordenados, Y fija; contadores del ESP32 de motores idénticos en los 4.

| Apoyo | Roll final del apoyo | Roll al volver | ToF1 partida → máx |
|---|---|---|---|
| 1 | +30.94° | −14.88° | 247 → 556 mm |
| 2 | +30.56° | −15.46° | 247 → 554 mm |
| 3 | +30.56° | −15.34° | 247 → 554 mm |
| 4 (video) | +30.44° | −15.49° | 247 → 556 mm |

0 errores E y 0 recuperaciones en toda la grabación; hueco máx. del IMU en movimiento 0.21 s. Recorrido del roll 44.5° para 49.15° ordenados (signo invertido respecto a la interfaz). La partida se corre ~1.6° entre ensayos con los mismos contadores → juego mecánico. ToF1 a 245–250 mm en la partida, por debajo del rango validado.

# Resumen de trabajo — Semana 14

**Período:** 14/11/2026 – 20/11/2026
**Responsable:** Alessandro Jesus Felix Tello

Foco de la semana: **calibración de la celda con una masa verificada y primera comparación contra la AMTI en todo el rango**, **validación de los dos ToF** (interferencia y estabilidad) y **exactitud angular del IMU frente a un inclinómetro digital**. Dos hallazgos cambian el plan: el adaptador de la celda roza en las varillas y no transmite la carga de forma estable, y la ganancia del BNO055 ya no es la que se midió en la S9.

---

## 1. Celda de carga y AMTI

### 1.1 Verificación de la AMTI con una pesa (P-25 a P-28)
Antes de usar la AMTI como referencia se comprobó su unidad y su exactitud con una pesa.

- **Unidades:** el export `.txt` está en **N y N·m**; el archivo `.bsf` guarda **lbf y lbf·in**.
- La pesa marcada "2.5 kg" pesó en realidad **2246 g (22.03 N)** en balanza. Contra ese valor, la AMTI marca en promedio **+0.5 %** (con la línea base tomada justo antes de apoyar la pesa), con una dispersión de ~±3 % entre tomas. El −11 % que se veía al principio venía de la masa nominal, no de la plataforma.
- `Trial00537.txt` resultó ser el export del mismo registro que `Trial00536.bsf`, no una toma independiente.

| ![Verificación de la AMTI](../../Evidencias/graficos-S14/verificacion_amti_pesa_S14.png) |
|---|
| P-25 a P-28: Fz de la AMTI con la pesa de 2246 g en cada toma |

### 1.2 Calibración de la celda con la masa verificada (C-39, P-29, P-30)
Con la misma pesa de 22.03 N se fijaron la tara y el factor en la NVS del ESP32:

- **Factor nuevo: 0.00023001 N/cuenta** (el anterior, 0.00024704, leía +7.4 %; el de la S7 leía 4.8× de más).
- 5 ciclos de quitar/poner la pesa: media **21.87 N (−0.71 %)**, **repetibilidad 0.017 N (0.08 %)**.
- Ruido en vacío 0.044 N, deriva −0.03 N/min.
- Después de la primera carga el cero queda en **−0.40 N** y no vuelve; con la pesa quieta 4 min la lectura baja 0.25 N en el primer minuto y luego se estabiliza. Es asentamiento mecánico con la historia de carga; con una sola masa (~2 % de la capacidad) no se puede separar de un error de ganancia.

| ![Ciclos de calibración](../../Evidencias/graficos-S14/calibracion_celda_ciclos_S14.png) |
|---|
| P-29: cinco ciclos con la pesa de 2246 g tras la calibración |

### 1.3 Reinterpretación de la comparación de la S11 (P-31)
La pendiente 5.15 de la S11 se explicaba casi por completo por dos cosas: la Fz de la AMTI estaba en **lbf** (×4.448) y los datos de la celda se grabaron con el factor anterior (+7.4 %), no con el de la S7. Corregido, la relación celda/AMTI queda en **1.05–1.08**. Quedan +5 a +8 % sin explicar. Los archivos de la AMTI de esa prueba no están guardados, así que el ajuste no se puede rehacer.

| ![P-18 reinterpretado](../../Evidencias/graficos-S14/P18_reinterpretado_S14.png) |
|---|
| P-31: comparación de la S11 con el factor nuevo y la Fz en N |

### 1.4 Roce del adaptador (P-32, P-33)
Se pesaron las partes del montaje (adaptador + 4 varillas: **409 g = 4.01 N** sobre la celda; conjunto completo 2234 g) y se probó si el adaptador transmite su peso:

- **Ajuste flojo:** levantar el adaptador no cambia la lectura (se esperaban −4.01 N) → su peso no llega a la celda.
- **Ajuste apretado:** aparece una precarga de ~9 N y una deriva de **+0.5 a +1.1 N/min con saltos**, típica de carga retenida por fricción que cede de golpe.

Con este montaje la celda no ve una carga estable. Se diseñaron dos alternativas para dar holgura a las varillas: **agujeros más grandes** en la placa (Ø13.6 mm) y en la base guía (Ø13.2 mm), o **varillas de Ø11 mm** con ranura para anillo de retención (DIN 471), ambas con 0.6–0.8 mm por lado frente a los 0.3 mm actuales.

| ![Fricción del adaptador](../../Evidencias/graficos-S14/friccion_adaptador_parcial_S14.png) |
|---|
| P-33: lectura de la celda con el adaptador ajustado (deriva y saltos) |

### 1.5 Comparación celda vs AMTI en escalones (P-34)
Primera comparación en todo el rango (escalones de 15–30 N hasta ~600 N y descarga), alineando los dos registros por correlación (r = 0.992).

- **Zona muerta:** la celda sigue en 0 mientras la AMTI sube hasta ~40 N.
- **Histéresis:** a igual Fz, la celda marca 35–40 N más al descargar que al cargar.
- **Stick-slip:** dentro de cada escalón la AMTI baja unos N mientras la celda queda plana y después salta.
- Al final la celda queda en +3.3 N y, a cargas altas, marca más que la AMTI (pendiente 1.31 en carga, 1.19 en descarga).

Los cuatro primeros efectos coinciden con el roce de P-33; el exceso a carga alta no se explica solo con la fricción (posibles: no linealidad con un factor de un solo punto, carga no axial). **No sirve como calibración hasta corregir el adaptador.** Comparando con la S11, esa prueba solo tenía escalones de carga (no podía mostrar histéresis) y llegó a ~1270 N, por encima de la capacidad nominal de la celda (~980 N).

| ![Celda vs AMTI](../../Evidencias/graficos-S14/P34_escalones_celda_vs_amti_S14.png) |
|---|
| P-34: celda frente a la AMTI en carga y descarga |

| ![S11 vs S14](../../Evidencias/graficos-S14/comparacion_S11_S14_celda_amti.png) |
|---|
| Comparación de la S11 (P-18) con la de esta semana (P-34) |

### 1.6 Frecuencia de la celda
Se verificó que en el módulo HX711 de la galleta el pin **RATE está unido a GND**, por eso la celda queda fija en 10 SPS (~11.5 Hz medidos). Pasar a 80 SPS requiere cortar esa unión y llevar RATE a DVDD, con más ruido y una nueva calibración. No se cambia por ahora.

---

## 2. Sensores de distancia (ToF)

### 2.1 Interferencia entre los dos sensores (T-ToF4, C-40, P-35)
Se escribió `test_tof4.ino`, que permite activar solo el ToF1, solo el ToF2 o los dos sin volver a cargar el firmware, y `tof4.py`, que hace 9 tomas (3 por condición) en orden aleatorio. Objetivo común: panel de madera a **181.5 ± 1 mm**, con los conos de los dos sensores superpuestos (peor caso). Tres corridas válidas.

| Sensor | Δ (ambos − solo), media de 3 corridas | IC 95 % | Razón de std |
|---|---|---|---|
| ToF1 | +0.31 mm | [−0.94, +1.56] | 1.05–1.11 |
| ToF2 | −0.54 mm | [−1.27, +0.20] | 1.05–1.11 |

- **Sin interferencia significativa**: las dos diferencias están dentro de ±2 mm y el ruido no aumenta con los dos sensores activos.
- Status 0 en el 100 % de las lecturas y 0 errores I2C.
- Frente a la referencia, los dos miden con un sesgo de −0.5 a +1.6 mm. El −20 / −14 mm de la S13 no se reproduce: venía de la medición con cinta, no de los sensores.

### 2.2 Estabilidad en el tiempo (T-ToF5, P-36, P-37)
Registro continuo de 12 min con los dos sensores, en caliente y con arranque en frío (≥10 min desconectada). Criterio provisional hasta T-ToF1: cambio < 1.6 mm y deriva < 0.16 mm/min entre los minutos 2 y 12.

| Prueba | Sensor | Calentamiento (0–2 min) | Deriva 2–12 min | Resultado |
|---|---|---|---|---|
| En caliente (P-36) | ToF1 | +0.38 mm | +0.001 mm/min | Pasa |
| | ToF2 | +0.01 mm | +0.024 mm/min | Pasa |
| En frío (P-37) | ToF1 | **+1.46 mm** | −0.083 mm/min | Pasa |
| | ToF2 | +0.50 mm | +0.056 mm/min | Pasa |

- La deriva del ToF2 de hasta −0.6 mm/min que apareció en P-35 no se repite después de reapretar su sujeción: era mecánica, no térmica.
- El ToF1 tiene un efecto de arranque de ~1.5 mm que se asienta en 2–4 min → **dejar la galleta encendida ≥ 3–4 min antes de medir**.
- El nivel absoluto cambia 1–2 mm entre sesiones, más que la deriva dentro de una sesión; queda para T-ToF1.

| ![T-ToF5 en frío](../../Evidencias/pruebas-tof-S14/tof5_20261118_144055_graficas.png) |
|---|
| P-37: distancia de los dos ToF durante 12 min desde el arranque en frío |

### 2.3 Soportes reforzados
- **Asiento del ToF1 en la caja:** se rompió en la raíz del voladizo. Con un análisis de elementos finitos (PLA, 20 N en las orejas) se comparó el original con tres variantes. La elegida (asiento de 6 mm, cartela y puentes a la repisa) baja el esfuerzo máximo de 36.2 a **3.1 MPa** y la flecha de 1.89 a **0.09 mm** (factor de seguridad ≈ 8).
- **Soporte del ToF2 (v2):** asiento de 5 mm, nervios y base de 6 mm; el esfuerzo máximo baja de 14.5 a **4.7 MPa** y la flecha de 0.53 a **0.10 mm**. La cara de apoyo del sensor sigue en el mismo plano que el ToF1.
- Se diseñó además un soporte doble para los dos ToF.

| ![Asiento del ToF1](../../Claude%20outputs/asiento_tof1_reforzado/comparacion_3d_asiento.png) |
|---|
| Asiento del ToF1: original frente a la versión reforzada |

---

## 3. IMU: exactitud angular

### 3.1 T-IMU2 frente a un inclinómetro digital (P-38)
Roll a 0/10/20/30° (3 tomas por ángulo, orden aleatorio), con el IMU sobre el soporte de arco y un inclinómetro digital Vogel (resolución 0.1°) como referencia.

- Recta roll = a · ref + b: **a = 0.993 ± 0.008** (el intervalo incluye 1 y excluye el 0.970 de la S9) y **b = +1.21°**, un desfase constante que se elimina con el cero.
- Error residual máximo **0.30°** (criterio < 0.5°) → **pasa**. Repetibilidad entre tomas 0.10–0.38°.
- Una primera sesión se interrumpió porque el BNO055 se desconectó; se descartó completa.

### 3.2 Ángulo real del soporte de arco (P-39)
Para saber si el 0.97 de la S9 venía del arco, se midieron con el inclinómetro los 13 agujeros (0–60°) en subida y bajada.

- **El arco da su ángulo nominal** (real = 1.004 · nominal + 0.08°), con un juego de hasta 0.5–0.7° entre subida y bajada.
- Recalculando la recta de la S9 con los ángulos reales sale **0.966**: en la S9 el IMU de verdad medía ~3 % de menos.
- El IMU hoy, en 0–60°: **a = 0.9955 ± 0.0039**, error residual máximo 0.43°.

**La ganancia del IMU cambió entre la S9 y esta semana (0.966 → 0.996).** La causa no está identificada; entre las diferencias conocidas están la orientación del IMU (girado 180°), los offsets del acelerómetro que ahora se cargan desde la flash, el pitch del montaje y la calibración interna del BNO055.

| ![Arco con inclinómetro](../../Evidencias/pruebas-imu-S14/arco_20261119_164347_graficas.png) |
|---|
| P-39: ángulo real de los agujeros del arco y roll del IMU frente al inclinómetro |

### 3.3 T-IMU3, sesión independiente (P-40, P-41)
El 20/11 se repitió la medición en otra sesión, en dos partes:

- **Parte A** (IMU girado 180°, como en P-38/P-39; 0–60° cada 10°): **a = 1.003 ± 0.007**, error residual máximo 0.32° → confirma la ganancia ≈ 1 en una sesión distinta. Con el mismo procedimiento, la recta de la S9 da 0.971.
- **Parte B** (IMU en la orientación original de la S9): solo se registraron 0, 10 y 20° antes de detener la prueba; las pruebas del IMU quedan **en standby**. Con esos 3 puntos, el roll sin corregir da una pendiente de ~0.995 y el roll con la corrección de la S9 (`RollCorr`) ~1.027 → **la corrección de la S9 hoy sobrecorrige ~3 %**. Es un resultado preliminar que hay que completar hasta 60°.

En esa sesión el IMU dio dos problemas de conexión: al inicio no respondía en el bus (se reacomodó el cable) y después apareció un corto SCL–GND de 3.3 Ω en el cable/placa, que se reparó.

| ![T-IMU3 parte A](../../Evidencias/pruebas-imu-S14/arco_20261120_115054_graficas.png) |
|---|
| P-40: T-IMU3 parte A, roll del IMU frente al inclinómetro en 0–60° |

---

## 4. Compras
Se preparó la solicitud de compra de un **módulo ADC AD7606** (8 canales, 16 bits, muestreo simultáneo; para leer la AMTI y otros sensores al mismo instante) y de una **celda de carga tipo fuelle de 0–200 kg** (exactitud 0.2 %), como referencia para el lazo de control de fuerza.

---

## 5. Dificultades

- **Adaptador de la celda:** el roce de las varillas impide que la carga llegue de forma estable a la celda (zona muerta, histéresis y saltos). Mientras no se corrija, ninguna prueba con el adaptador sirve para calibrar.
- **Ganancia del IMU:** la corrección de la S9 ya no corresponde al sensor actual y no se sabe qué cambió.
- **Cable del IMU:** se desconectó una vez al mover la placa y tuvo un corto SCL–GND; hay que asegurarlo.
- **Datos de la AMTI de la S11:** no se guardaron, así que esa comparación no se puede rehacer.

---

## 6. Pendientes para la siguiente semana

- Imprimir el adaptador con holgura (o las varillas de Ø11), verificar que la placa baje y suba libre, repetir P-33 y volver a calibrar la celda con el adaptador montado.
- Calibración celda vs AMTI en todo el rango (hasta ~550 N, carga centrada, cero en ambas antes de cada toma, export `.txt`) y con 2–3 masas conocidas para separar el corrimiento del cero de un error de ganancia.
- *(En standby)* Completar T-IMU3 parte B (0–60°) en la orientación de la S9 y decidir si se reemplaza la corrección de la S9 por solo el cero.
- Corregir en `test_wifi_ap_bno055.ino` el filtro del pitch para que vuelva al rango ±180°; asegurar el cable del IMU.
- T-ToF1: distancia en varios puntos con vernier para separar offset y ganancia, explicar el cambio de 1–2 mm entre sesiones y fijar el criterio definitivo de T-ToF5.
- Imprimir el asiento reforzado del ToF1 y el soporte v2 del ToF2.

---

## 7. Fuentes
- `Evidencias/pruebas-amti-S14/`: trials de la AMTI (P-25 a P-28, P-34) y `analizar_trial542.py`.
- `Evidencias/calibracion-celda-S14/`: calibración (P-29, P-30), prueba de fricción (P-33), `resumen_calibracion.md` y scripts de registro y análisis.
- `Evidencias/pruebas-tof-S14/`: T-ToF4 (P-35) y T-ToF5 (P-36, P-37); `Firmware/test_tof4/` (`test_tof4.ino`, `tof4.py`, `tof5.py`).
- `Evidencias/pruebas-imu-S14/`: T-IMU2 (P-38), arco (P-39) y T-IMU3 (P-40, P-41); `Firmware/test_imu2/` (`imu2.py`, `arco.py`).
- `Evidencias/graficos-S14/`: gráficos de la celda y la AMTI.
- `Claude outputs/adaptador_holgura/`, `varilla_d11/`, `asiento_tof1_reforzado/`, `soporte_tof2_v2/`, `soporte_doble_tof/`, `plataforma_imu/` (plataforma del IMU con agujeros M2.5 y ensamble del soporte a 30° con la PCB): piezas rediseñadas y análisis de esfuerzos. `referencia_angular_T-IMU2.svg`: esquema de la referencia por alturas con vernier.
- `Claude outputs/Compra_AD7606.xlsx`: solicitud de compra.
- `Registro-Trazabilidad.md`: cambios C-39 y C-40 y pruebas P-25 a P-41.

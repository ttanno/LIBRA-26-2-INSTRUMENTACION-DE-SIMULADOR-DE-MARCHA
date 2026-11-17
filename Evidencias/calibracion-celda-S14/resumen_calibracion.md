# Calibración de la celda (HX711) con la pesa de 2246 g — S14

Masa 2.246 kg → F_ref = 22.0257 N (g = 9.80665). Tara del paso a: 395251 cuentas.

## a. Vacío después de la tara (20 s)

- 258 muestras; media -69 cuentas respecto a la tara; std 191 cuentas = 0.044 N; deriva -123 cuentas/min (-0.028 N/min); mín/máx -909 / +194 cuentas

## b. Factor nuevo

- Factor calculado por el ESP32 (`k2.246`, 20 muestras): **0.00023001 N/cuenta**
- Con los 15 s del CSV: Δ = 95570 cuentas (std 79) → 0.00023047 N/cuenta (+0.20 % frente al del ESP32)
- Cociente nuevo / anterior (0.00024704) = **0.9311** → el anterior leía +7.4 %
- Cociente nuevo / S7 (0.001098) = **0.2095** → el de la S7 leía 4.77 veces la fuerza real

## c. Verificación: 5 ciclos

Tramos: 5 con pesa, 6 sin pesa (fases del cronómetro). Se descartan los primeros 2 s de cada tramo y se usan 15 s (con) / 10 s (sin).

| Ciclo | Inicio (s) | n | Media (N) | Std (N) | Error abs. (%) | Cero antes / después (N) | Neta (N) | Error neto (%) |
|---|---|---|---|---|---|---|---|---|
| 1 | 20.0 | 173 | 21.866 | 0.010 | -0.73 | -0.408 / -0.403 | 22.271 | +1.11 |
| 2 | 49.0 | 174 | 21.891 | 0.010 | -0.61 | -0.403 / -0.384 | 22.285 | +1.18 |
| 3 | 78.0 | 172 | 21.861 | 0.012 | -0.75 | -0.384 / -0.384 | 22.244 | +0.99 |
| 4 | 107.0 | 172 | 21.882 | 0.186 | -0.65 | -0.384 / -0.399 | 22.273 | +1.12 |
| 5 | 136.0 | 173 | 21.847 | 0.014 | -0.81 | -0.399 / -0.385 | 22.239 | +0.97 |

- Media de los 5 ciclos: **21.869 N** (error -0.71 %); neta 22.263 N (+1.08 %)
- Repetibilidad entre ciclos: std 0.017 N (0.08 %), rango 0.044 N; neta: std 0.020 N, rango 0.046 N
- Error máximo de un ciclo: 0.81 % (absoluto), 1.18 % (neto)
- Cero en los tramos sin pesa: -0.408, -0.403, -0.384, -0.384, -0.399, -0.385 N; deriva +0.008 N/min; rango 0.025 N
- Ruido dentro de cada tramo: std media 0.046 N con pesa, 0.010 N sin pesa

## P-18 reinterpretado

Los CSV de P-18 se grabaron con **0.00024704 N/cuenta** (comprobado con raw_code y force_N de `hx711_20261027_144216.csv` y `_144423.csv`), no con el de la S7 como dice el resumen S11. Los archivos de la AMTI de Trial00530/00533 no están en el repositorio ni en el disco (solo las gráficas de `pruebas-fuerza-amti-S11/`), así que el ajuste no se puede rehacer. Como F = (raw − tara)·k, recalcular la fuerza con el factor nuevo multiplica la pendiente y la ordenada por el mismo cociente (0.9311).

| Ensayo | Pendiente P-18 | Pendiente con factor nuevo | Si Fz en N | Si Fz en lbf (celda/AMTI) |
|---|---|---|---|---|
| Ensayo 1 (Trial00530) | 5.15 | **4.79** (ordenada -24 N) | 4.79 | **1.078** |
| Ensayo 2 (Trial00533) | 5.03 | **4.68** (ordenada -19 N) | 4.68 | **1.053** |

Saturación de la AMTI en P-18: ~115 unidades ≈ 580 N de la celda con el factor anterior → 540 N con el nuevo → 4.70 N por unidad, cerca de 1 lbf = 4.448 N.


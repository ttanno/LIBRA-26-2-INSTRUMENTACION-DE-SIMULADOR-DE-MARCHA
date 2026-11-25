# Celda con masas conocidas — fuerza_20261124b

Masa B 4579 g = 44.90 N; pesa 2246 g = 22.03 N; masa B + pesa 66.93 N. Lectura `force_N` del ESP32 (factor y tara guardados). Se descartan los primeros 3 s de cada tramo.

| Fase | Esperado (N) | Lectura (N) | Std (N) | Error (N) | Error (%) | Neta vs cero previo (N) |
|---|---|---|---|---|---|---|
| ref0 | 0.00 | +0.247 | 0.025 | +0.247 | — | +0.000 |
| P1 | 44.90 | +44.472 | 0.063 | -0.432 | -0.96 | +44.225 |
| PW1 | 66.93 | +66.132 | 0.078 | -0.799 | -1.19 | +65.885 |
| Pd1 | 44.90 | +45.817 | 0.076 | +0.912 | +2.03 | +45.570 |
| Z1 | 0.00 | +0.260 | 0.026 | +0.260 | — | +0.000 |
| W1 | 22.03 | +21.347 | 0.024 | -0.679 | -3.08 | +21.087 |
| Z2 | 0.00 | +0.197 | 0.020 | +0.197 | — | +0.000 |
| P2 | 44.90 | +43.435 | 0.040 | -1.469 | -3.27 | +43.238 |
| PW2 | 66.93 | +64.540 | 0.065 | -2.390 | -3.57 | +64.343 |
| Pd2 | 44.90 | +43.551 | 0.015 | -1.353 | -3.01 | +43.354 |
| Z3 | 0.00 | +0.182 | 0.025 | +0.182 | — | +0.000 |
| W2 | 22.03 | +22.000 | 0.029 | -0.026 | -0.12 | +21.818 |
| Z4 | 0.00 | +0.237 | 0.024 | +0.237 | — | +0.000 |

## Ganancia y linealidad

- Recta lectura = a · esperado + b (cero inicial + 8 tramos con carga): **a = 0.9746**, b = +0.343 N, residuo máx 1.709 N
- Con la lectura neta (restando el cero previo): a = 0.9725, b = +0.228 N
- Error relativo por tramo: -3.57 a +2.03 %
- Ganancia dentro de ±1 %: **no**

## Histéresis y cero

- Masa B bajando − subiendo: +1.345, +0.116 N (tolerancia ±0.10 N) → **no**
- Cero respecto de ref0 en cada vuelta a vacío: +0.013, -0.050, -0.065, -0.010 N (tolerancia ±0.10 N) → **sí**

**Veredicto: revisar** — ganancia fuera de ±1 %; histéresis en la masa B.

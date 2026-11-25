# Celda con masas conocidas — fuerza_20261124b

Masa B 4579 g = 44.90 N; pesa 2246 g = 22.03 N; masa B + pesa 66.93 N. Lectura `force_N` del ESP32 (factor y tara guardados). Se descartan los primeros 3 s de cada tramo.

| Fase | Esperado (N) | Lectura (N) | Std (N) | Error (N) | Error (%) | Neta vs cero previo (N) |
|---|---|---|---|---|---|---|
| ref0 | 0.00 | +1.326 | 0.029 | +1.326 | — | +0.000 |
| P1 | 44.90 | +44.198 | 0.035 | -0.706 | -1.57 | +42.872 |
| PW1 | 66.93 | +65.612 | 0.072 | -1.318 | -1.97 | +64.286 |
| Pd1 | 44.90 | +44.983 | 0.070 | +0.078 | +0.17 | +43.657 |
| Z1 | 0.00 | +0.230 | 0.021 | +0.230 | — | +0.000 |
| W1 | 22.03 | +20.758 | 0.020 | -1.268 | -5.76 | +20.528 |
| Z2 | 0.00 | +0.223 | 0.023 | +0.223 | — | +0.000 |
| P2 | 44.90 | +44.065 | 0.021 | -0.839 | -1.87 | +43.843 |
| PW2 | 66.93 | +65.553 | 0.067 | -1.378 | -2.06 | +65.330 |
| Pd2 | 44.90 | +44.530 | 0.168 | -0.375 | -0.84 | +44.307 |
| Z3 | 0.00 | +0.095 | 0.034 | +0.095 | — | +0.000 |
| W2 | 22.03 | +21.650 | 0.037 | -0.376 | -1.71 | +21.555 |
| Z4 | 0.00 | +0.034 | 0.025 | +0.034 | — | +0.000 |

## Ganancia y linealidad

- Recta lectura = a · esperado + b (cero inicial + 8 tramos con carga): **a = 0.9719**, b = +0.576 N, residuo máx 1.225 N
- Con la lectura neta (restando el cero previo): a = 0.9748, b = -0.268 N
- Error relativo por tramo: -5.76 a +0.17 %
- Ganancia dentro de ±1 %: **no**

## Histéresis y cero

- Masa B bajando − subiendo: +0.784, +0.464 N (tolerancia ±0.10 N) → **no**
- Cero respecto de ref0 en cada vuelta a vacío: -1.096, -1.104, -1.231, -1.292 N (tolerancia ±0.10 N) → **no**

**Veredicto: revisar** — ganancia fuera de ±1 %; el cero no vuelve; histéresis en la masa B.

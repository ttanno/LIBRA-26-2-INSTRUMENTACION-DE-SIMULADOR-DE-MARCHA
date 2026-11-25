# Celda con masas conocidas — fuerza_20261124b

Masa B 4579 g = 44.90 N; pesa 2246 g = 22.03 N; masa B + pesa 66.93 N. Lectura `force_N` del ESP32 (factor y tara guardados). Se descartan los primeros 3 s de cada tramo.

| Fase | Esperado (N) | Lectura (N) | Std (N) | Error (N) | Error (%) | Neta vs cero previo (N) |
|---|---|---|---|---|---|---|
| ref0 | 0.00 | +0.033 | 0.024 | +0.033 | — | +0.000 |
| P1 | 44.90 | +0.193 | 0.012 | -44.711 | -99.57 | +0.161 |

## Ganancia y linealidad

- Recta lectura = a · esperado + b (cero inicial + 1 tramos con carga): **a = 0.0036**, b = +0.033 N, residuo máx 0.000 N
- Con la lectura neta (restando el cero previo): a = 0.0018, b = +0.080 N
- Error relativo por tramo: -99.57 a -99.57 %
- Ganancia dentro de ±1 %: **no**

## Histéresis y cero

- Masa B bajando − subiendo: sin datos (tolerancia ±0.10 N) → **no**
- Cero respecto de ref0 en cada vuelta a vacío:  N (tolerancia ±0.10 N) → **sí**

**Veredicto: revisar** — ganancia fuera de ±1 %; histéresis en la masa B.

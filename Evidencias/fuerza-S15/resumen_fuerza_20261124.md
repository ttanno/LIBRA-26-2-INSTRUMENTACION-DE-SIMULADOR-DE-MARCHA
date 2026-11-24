# Prueba de roce del adaptador sobre la celda — S15 (varillas Ø11, repetición de P-33)

Factor 0.00023001 N/cuenta (C-39, sin recalibrar). Tara del paso 1: 397402 cuentas, con el adaptador montado. Referencias: adaptador 1.96 N (200 g), pesa 22.03 N (2246 g, P-28). Se descartan los primeros 2 s de cada tramo.

## Paso 1: asentamiento y tara

- Asentamiento (60 s, antes de la tara, respecto de la tara nueva): media +0.004 N, pendiente +0.010 N/min
- 20 s después de la tara: media -0.004 N, std 0.059 N

## Paso 2: adaptador levantado / puesto (3 ciclos)

| Ciclo | Cero antes (N) | Sin adaptador (N) | Std (N) | Cero después (N) | Δcero (N) | Lectura neta (N) | Error vs −1.96 N |
|---|---|---|---|---|---|---|---|
| 1 | -0.001 | -1.530 | 0.024 | -0.175 | -0.174 | -1.441 | +0.520 N (-26.5 %) |
| 2 | -0.175 | -1.559 | 0.019 | -0.287 | -0.112 | -1.328 | +0.633 N (-32.3 %) |
| 3 | -0.287 | -1.553 | 0.023 | -0.315 | -0.027 | -1.252 | +0.709 N (-36.1 %) |

- Media sin adaptador (neta): **-1.341 N** frente a −1.96 N → error +0.621 N (-31.7 %); std entre ciclos 0.095 N
- Cero con el adaptador: -0.001, -0.175, -0.287, -0.315 N

## Paso 3: pesa puesta / quitada (3 ciclos)

| Ciclo | Cero antes (N) | Con pesa (N) | Std (N) | Error abs. | Cero después (N) | Δcero (N) | Neta (N) | Error neto |
|---|---|---|---|---|---|---|---|---|
| 1 | +0.202 | 22.169 | 0.505 | +0.65 % | +0.036 | -0.166 | 22.051 | +0.11 % |
| 2 | +0.036 | 21.599 | 0.189 | -1.94 % | +0.052 | +0.016 | 21.555 | -2.14 % |
| 3 | +0.052 | 21.744 | 0.065 | -1.28 % | -0.013 | -0.065 | 21.725 | -1.37 % |

- Media con pesa: **21.837 N** (-0.85 %); neta 21.777 N (-1.13 %)
- Repetibilidad entre ciclos: std 0.296 N (1.35 %); neta 0.252 N
- Cero sin pesa: +0.202, +0.036, +0.052, -0.013 N

## Paso 4: 60 s sin carga extra

- Primeros 10 s +0.015 N → últimos 10 s -0.033 N (cambio -0.048 N); pendiente -0.044 N/min; std 0.035 N

## Histéresis del cero

- Δcero por ciclo, adaptador: -0.174, -0.112, -0.027 N
- Δcero por ciclo, pesa: -0.166, +0.016, -0.065 N
- Cero acumulado desde la tara: después del paso 2 -0.315 N, después del paso 3 -0.013 N, al final del paso 4 -0.033 N
- Comparación: en P-29 el cero quedó en -0.40 N tras la primera descarga (22 N) y en P-30 la lectura con carga bajó ~-0.25 N en el primer minuto.

## Veredicto

- Adaptador dentro de ±3 %: no; cero dentro de ±0.05 N en todos los ciclos y al final: no; corrimiento sistemático: no
- **(b) Roce.** El adaptador da menos de 1.96 N. Recomendación: alinear las varillas o agrandar los agujeros de la base y repetir `k2.246` con el adaptador montado.


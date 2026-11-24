# Prueba de roce del adaptador sobre la celda — S15 (varillas Ø11, repetición de P-33)

Factor 0.00023001 N/cuenta (C-39, sin recalibrar). Tara del paso 1: 398083 cuentas, con el adaptador montado. Referencias: adaptador 1.96 N (200 g), pesa 22.03 N (2246 g, P-28). Se descartan los primeros 2 s de cada tramo.

## Paso 1: asentamiento y tara

- Asentamiento (60 s, antes de la tara, respecto de la tara nueva): media -0.046 N, pendiente -0.038 N/min
- 20 s después de la tara: media -0.078 N, std 0.025 N

## Paso 2: adaptador levantado / puesto (3 ciclos)

| Ciclo | Cero antes (N) | Sin adaptador (N) | Std (N) | Cero después (N) | Δcero (N) | Lectura neta (N) | Error vs −1.96 N |
|---|---|---|---|---|---|---|---|
| 1 | +0.080 | -1.783 | 0.018 | -0.181 | -0.261 | -1.733 | +0.228 N (-11.6 %) |
| 2 | -0.181 | -1.772 | 0.019 | -0.195 | -0.014 | -1.584 | +0.378 N (-19.3 %) |
| 3 | -0.195 | -1.761 | 0.020 | +0.002 | +0.197 | -1.665 | +0.297 N (-15.1 %) |

- Media sin adaptador (neta): **-1.660 N** frente a −1.96 N → error +0.301 N (-15.3 %); std entre ciclos 0.075 N
- Cero con el adaptador: +0.080, -0.181, -0.195, +0.002 N

## Paso 3: pesa puesta / quitada (3 ciclos)

| Ciclo | Cero antes (N) | Con pesa (N) | Std (N) | Error abs. | Cero después (N) | Δcero (N) | Neta (N) | Error neto |
|---|---|---|---|---|---|---|---|---|
| 1 | -0.175 | 21.867 | 0.038 | -0.72 % | -0.157 | +0.018 | 22.034 | +0.04 % |
| 2 | -0.157 | 21.448 | 0.030 | -2.62 % | -0.226 | -0.069 | 21.640 | -1.75 % |
| 3 | -0.226 | 20.879 | 0.036 | -5.21 % | -0.339 | -0.113 | 21.161 | -3.92 % |

- Media con pesa: **21.398 N** (-2.85 %); neta 21.612 N (-1.88 %)
- Repetibilidad entre ciclos: std 0.496 N (2.25 %); neta 0.437 N
- Cero sin pesa: -0.175, -0.157, -0.226, -0.339 N

## Paso 4: 60 s sin carga extra

- Primeros 10 s -0.432 N → últimos 10 s -0.379 N (cambio +0.052 N); pendiente +0.074 N/min; std 0.032 N

## Histéresis del cero

- Δcero por ciclo, adaptador: -0.261, -0.014, +0.197 N
- Δcero por ciclo, pesa: +0.018, -0.069, -0.113 N
- Cero acumulado desde la tara: después del paso 2 +0.002 N, después del paso 3 -0.339 N, al final del paso 4 -0.379 N
- Comparación: en P-29 el cero quedó en -0.40 N tras la primera descarga (22 N) y en P-30 la lectura con carga bajó ~-0.25 N en el primer minuto.

## Veredicto

- Adaptador dentro de ±3 %: no; cero dentro de ±0.05 N en todos los ciclos y al final: no; corrimiento sistemático: no
- **(b) Roce.** El adaptador da menos de 1.96 N. Recomendación: alinear las varillas o agrandar los agujeros de la base y repetir `k2.246` con el adaptador montado.


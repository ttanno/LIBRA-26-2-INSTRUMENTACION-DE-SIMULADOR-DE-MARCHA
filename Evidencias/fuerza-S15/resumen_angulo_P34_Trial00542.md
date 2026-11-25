# Celda vs AMTI según el ángulo de la carga — P34_Trial00542

- Celda: `integracion_20261117_180529_raw.log` (log_integracion.py (celda + IMU + ToF)), 940 muestras, 11.5 Hz.
- AMTI: `Trial00542.bsf` (bsf (lbf → N), 120 s). Alineación: **AMTI = celda + 7.591 s**, r = 0.9922.
- Cero en t = 0.0–4.9 s (celda +0.02 N; AMTI Fx -0.01, Fy +0.13, Fz -1.49 N).
- Muestras usadas: Fz > 30 N y AMTI casi estática (std de Fz < 3 N en 0.3 s): **500** de 661 con carga.

## 1. Dirección de la carga (AMTI)

- Ángulo respecto de la vertical φ: media 13.7°, rango 9.4–15.1°; azimut medio -4° (0° = +X de la AMTI).

## 2. ¿Con qué coincide la celda?

| Referencia | Pendiente a | Ordenada (N) | RMSE (N) |
|---|---|---|---|
| Fz (vertical) | 1.2632 | -42.65 | 22.95 |
| \|F\| (magnitud total) | 1.2321 | -43.97 | 22.44 |
| Eje efectivo (F·n̂) | — | — | — |

- **Eje efectivo no identificable en esta prueba:** la dirección de la carga casi no cambió (std de φ 1.5°, número de condición 15), así que Fx, Fy y Fz suben juntos y no se puede separar su efecto. Para medirlo hay que cargar a propósito con varios ángulos (p. ej. vertical, ~5°, ~10°, ~15°) o en varios azimuts. Por lo mismo, con un ángulo casi fijo tampoco se distingue bien si la celda mide Fz o |F| (a 14° difieren 2.9 %).
- Si la celda fuera ideal y estuviera vertical: a = 1, bx = by = 0. Una inclinación del eje efectivo igual a la de la carga indica que la celda mide la magnitud (está alineada con la carga); bx, by grandes sin inclinación real del montaje indican sensibilidad lateral (carga fuera de eje, roce).

## 3. Error por ángulo de la carga

| φ (°) | n | Fz media (N) | Celda − Fz (%) | Celda − \|F\| (%) |
|---|---|---|---|---|
| 8–12 | 81 | 179 | -53.1 | -53.9 |
| 12–16 | 419 | 226 | -4.2 | -7.2 |

## 4. Inclinación del montaje (IMU)

- Cero del IMU: roll -0.44°, pitch 178.75° (calibración del acelerómetro durante la prueba: 0–0).
- Con carga: Δroll -3.06° (rango -5.31 a -0.56), Δpitch -0.25° (rango -0.78 a +0.17); inclinación máx 5.31°.
- Inclinación del montaje por carga: Δroll -0.91°/100 N, Δpitch -0.01°/100 N (recta frente a |F|). Si no es ~0, el montaje cede (holgura de las varillas, flexión del PLA o de la base).
- Compara la inclinación del montaje con la del eje efectivo (sección 2): si coinciden, la celda sigue al montaje; si el montaje casi no se inclina y el eje efectivo sí, la desviación viene de la carga lateral sobre la celda/varillas.
- Para pasar Δroll/Δpitch a los ejes X/Y de la AMTI hace falta saber cómo está orientado el IMU respecto de la plataforma (anótalo en cada prueba).

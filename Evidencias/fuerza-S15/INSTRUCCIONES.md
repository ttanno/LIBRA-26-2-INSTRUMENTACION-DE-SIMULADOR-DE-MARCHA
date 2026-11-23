# Fuerza — S15: varillas Ø11, recalibración y celda vs AMTI

Firmware: `Firmware/test_hx711/test_hx711.ino` (el mismo de P-29/P-33). Puerto COM7; visor y monitor serie cerrados. Galleta encendida ≥ 5 min antes de empezar.

## Antes de empezar

1. Monta el adaptador con las **varillas Ø11 + anillos** y comprueba a mano que la placa **baje y suba libre** en todo su recorrido, sin trabarse.
2. Pesa en la balanza **adaptador + 4 varillas Ø11 + anillos** (la carga que queda sobre la celda). Con las Ø12 era 409 g (P-32).
3. Abre `correr_fuerza_1_roce_y_calibracion.bat` con el Bloc de notas y cambia `MADAP` (en kg), la fecha en `S` si no es hoy, y el puerto si no es COM7.

## Parte A–C: `correr_fuerza_1_roce_y_calibracion.bat` (~20 min, sin la AMTI)

| Paso | Qué hace | Para qué |
|---|---|---|
| 0 | Encabezado de arranque | Guarda la tara y el factor que tenía la flash |
| 1–4 | Repetición de P-33 con las varillas nuevas | ¿Llega el peso del adaptador a la celda y vuelve el cero? |
| — | `analizar_friccion.py` → veredicto (a), (b) o (c) | Solo se sigue si sale **(a) sin roce** |
| 5a–5b | Tara en vacío + `k2.246` con la pesa centrada, **con el adaptador montado** | Factor nuevo (reemplaza C-39) |
| 6 | Masas conocidas: pylon, pylon + pesa, pylon (bajando), vacío, pesa, vacío; 2 vueltas | Ganancia con 3 cargas, histéresis y si el cero vuelve |

Si la pesa no se puede apoyar sobre el pylon, en las fases `PW` usa otra masa conocida y anótala.

Resultados: `resumen_fuerza_<fecha>.md` (roce) y `resumen_fuerza_<fecha>_masas.md`; gráficas en `Evidencias/graficos-S15/`.

## Parte D: `correr_fuerza_2_amti.bat` (~15 min, con la AMTI)

Solo si la parte C dio ganancia dentro de ±1 % y el cero vuelve.

1. Montaje completo (base + celda + adaptador + pylon) centrado sobre la AMTI; cable de la celda fijo y sin colgar fuera.
2. En el software de la AMTI: **cero con todo puesto**; trial de **300 s** a 1000 Hz.
3. Arranca el trial y después presiona una tecla en el `.bat`. La ventana va diciendo cada nivel: golpe corto de sincronización, subida de ~50 en ~50 N hasta ~550 N (10 s por escalón), bajada, sin carga y otro golpe.
4. Carga centrada y vertical. Mira la Fz en vivo de la AMTI para llegar a cada nivel y **mantenla quieta** hasta que cambie la ventana (se usan los últimos 5 s de cada escalón).
5. Al terminar, detén el trial, **expórtalo a .txt (N)** y copia el `.txt` y el `.bsf` a esta carpeta. Se hacen 2 repeticiones.

Análisis (cambia los números de trial):

```
py analizar_escalones.py --sesion fuerza_20261123 --nombre e1_escalones --amti Trial000xx.txt
py analizar_escalones.py --sesion fuerza_20261123 --nombre e2_escalones --amti Trial000yy.txt
```

Da la alineación (correlación y verificación con los dos golpes), una tabla por escalón, las rectas celda = a·AMTI + b en subida y bajada, la histéresis, la zona muerta y el cero final, comparados con P-34. Los objetivos (|a − 1| ≤ 2 %, histéresis ≤ 2 % de la carga máx, sin zona muerta, cero final ±1 N) son propuestos y se ajustan al inicio de `analizar_escalones.py`.

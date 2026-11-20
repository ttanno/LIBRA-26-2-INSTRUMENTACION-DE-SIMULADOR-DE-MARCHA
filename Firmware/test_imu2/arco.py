"""
Angulo real de los 13 agujeros del soporte de arco (0-60 deg cada 5 deg) con el
inclinometro digital, en subida (0 -> 60) y bajada (60 -> 0), como en la S9.
En cada agujero se graban ademas 10 s del BNO055 (firmware test_wifi_ap_bno055).

  py arco.py --sesion nueva --incl "Vogel Germany ..."
  py arco.py --sesion <base> --incl_lectura 25.3      (graba el siguiente agujero)
  py arco.py --sesion <base> --descartar              (borra el ultimo agujero grabado)
  py arco.py --analizar <base>

El analisis recalcula la recta de la S9 (resumen_linealidad_S9.csv) con los
angulos reales de cada agujero y direccion, y ajusta la recta del IMU de hoy.
"""
import argparse, csv, datetime as dt, os, statistics as stt, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imu2 import parsear, ols, CARPETA  # noqa: E402

AGUJEROS = list(range(0, 61, 5))
def secuencia(paso_deg=5):
    ag = list(range(0, 61, paso_deg))
    return [("subida", g) for g in ag] + [("bajada", g) for g in reversed(ag)]


SECUENCIA = secuencia(5)
GRABACION_S = 10.0
ASENTAMIENTO_S = 3.0
S9_CSV = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "test_wifi_ap_bno055",
                                       "visor_python", "resumen_linealidad_S9.csv"))
CAMPOS = ["paso", "direccion", "agujero", "incl", "t_ini", "n", "roll", "roll_std", "pitch", "calib", "nota", "roll_corr"]


def leer(base):
    with open(base + "_agujeros.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def escribir(base, filas):
    with open(base + "_agujeros.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, CAMPOS); w.writeheader(); w.writerows(filas)


def grabar(port, segundos, asent):
    import serial
    s = serial.Serial(); s.port, s.baudrate, s.timeout = port, 115200, 0.3
    s.dtr = s.rts = False; s.open()
    v = []
    try:
        s.reset_input_buffer()
        t0 = time.time()
        while time.time() < t0 + asent + segundos:
            p = parsear(s.readline().decode(errors="replace"))
            if p is not None and time.time() >= t0 + asent:
                v.append(p)
    finally:
        s.close()
    return v


def paso(a):
    if a.sesion == "nueva":
        os.makedirs(a.carpeta, exist_ok=True)
        base = os.path.join(a.carpeta, "arco_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S"))
        with open(base + "_config.txt", "w", encoding="utf-8") as f:
            f.write(f"inicio={dt.datetime.now().isoformat(timespec='seconds')}\ninclinometro={a.incl}\n"
                    f"secuencia=subida 0-60, bajada 60-0 (cada {a.paso_deg} deg)\npaso_deg={a.paso_deg}\n"
                    f"imu_grabacion_s={GRABACION_S}\n"
                    f"nota={a.nota}\nfirmware=Firmware/test_wifi_ap_bno055 (C-35/C-38)\n")
        escribir(base, [])
        SEC = secuencia(a.paso_deg)
        print(f"Sesión creada: {base}\nPaso 1/{len(SEC)}: {SEC[0][0]} → agujero {SEC[0][1]}°")
        return
    base = a.sesion
    filas = leer(base)
    cfg = dict(l.rstrip("\n").split("=", 1) for l in open(base + "_config.txt", encoding="utf-8") if "=" in l)
    SECUENCIA = secuencia(int(cfg.get("paso_deg", 5)))
    if a.descartar:
        if filas:
            u = filas.pop()
            escribir(base, filas)
            print(f"Descartado el paso {u['paso']} ({u['direccion']} {u['agujero']}°).")
        return
    k = len(filas)
    if k >= len(SECUENCIA):
        sys.exit("Secuencia completa; analiza con --analizar.")
    direc, g = SECUENCIA[k]
    if a.incl_lectura is None:
        sys.exit("Falta --incl_lectura (lectura del inclinómetro en °).")
    v = grabar(a.port, GRABACION_S, ASENTAMIENTO_S)
    if not v:
        sys.exit("Sin datos del IMU.")
    roll = [x[5] for x in v]
    fila = dict(paso=k + 1, direccion=direc, agujero=g, incl=a.incl_lectura, t_ini=f"{time.time():.1f}",
                n=len(v), roll=f"{stt.mean(roll):.3f}", roll_std=f"{stt.pstdev(roll):.3f}",
                pitch=f"{stt.mean(x[9] % 360 for x in v):.3f}", calib=",".join(map(str, v[-1][:4])), nota=a.nota or "",
                roll_corr=f"{stt.mean(x[10] for x in v):.3f}")
    filas.append(fila)
    escribir(base, filas)
    print(f"Paso {k + 1}/{len(SECUENCIA)} ({direc} {g}°): inclinómetro {a.incl_lectura}°, roll {stt.mean(roll):.2f}° "
          f"(rango {max(roll) - min(roll):.2f}°), Calib {fila['calib']}")
    if k + 1 < len(SECUENCIA):
        print(f"Siguiente: paso {k + 2} → {SECUENCIA[k + 1][0]} agujero {SECUENCIA[k + 1][1]}°")
    else:
        print("Secuencia completa.")


def analizar(base):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    filas = leer(base)
    real = {(f["direccion"], int(f["agujero"])): float(f["incl"]) for f in filas}
    L = [f"# Ángulo real de los agujeros del arco y recta de la S9 recalculada ({os.path.basename(base)})\n",
         "## Agujeros (inclinómetro)\n",
         "| Agujero (°) | Subida (°) | Bajada (°) | Media (°) | Media − nominal (°) | Subida − bajada (°) |",
         "|---|---|---|---|---|---|"]
    for g in AGUJEROS:
        s, b = real.get(("subida", g)), real.get(("bajada", g))
        vals = [x for x in (s, b) if x is not None]
        if not vals:
            continue
        m = sum(vals) / len(vals)
        L.append(f"| {g} | {'' if s is None else f'{s:.1f}'} | {'' if b is None else f'{b:.1f}'} | {m:.2f} | "
                 f"{m - g:+.2f} | {'' if None in (s, b) else f'{s - b:+.1f}'} |")
    ag = np.array(sorted({int(f['agujero']) for f in filas}))
    med = np.array([np.mean([real[(d, g)] for d in ("subida", "bajada") if (d, g) in real]) for g in ag])
    aa, bb, eaa, ebb, _, _ = ols(ag, med)
    L.append(f"\nRecta del arco: real = {aa:.4f} (± {eaa:.4f}) · nominal {bb:+.3f} (± {ebb:.3f})°.\n")

    # S9 recalculada
    s9 = list(csv.DictReader(open(S9_CSV, encoding="utf-8")))
    xs_nom, xs_real, ys = [], [], []
    for r in s9:
        k = (r["direccion"], int(r["angulo_real"]))
        if k in real:
            xs_nom.append(int(r["angulo_real"])); xs_real.append(real[k]); ys.append(float(r["promedio_medido"]))
    xs_nom, xs_real, ys = map(np.array, (xs_nom, xs_real, ys))
    a1, b1, ea1, eb1, r1, s1 = ols(xs_nom, ys)
    a2, b2, ea2, eb2, r2, s2 = ols(xs_real, ys)
    L += ["## Recta de la S9 (roll medio por agujero y dirección, 26 puntos)\n",
          "| Referencia | a | b (°) | std residual (°) | máx. |residuo| (°) |", "|---|---|---|---|---|",
          f"| Ángulo nominal (como en la S9) | {a1:.4f} ± {ea1:.4f} | {b1:+.3f} ± {eb1:.3f} | {s1:.3f} | {np.max(np.abs(r1)):.3f} |",
          f"| Ángulo real (inclinómetro) | {a2:.4f} ± {ea2:.4f} | {b2:+.3f} ± {eb2:.3f} | {s2:.3f} | {np.max(np.abs(r2)):.3f} |",
          f"\n- Puntos usados: {len(ys)} de {len(s9)}. Supone que el soporte y la forma de apoyar el pasador no cambiaron desde la S9."]

    # IMU de hoy
    x_i = np.array([float(f["incl"]) for f in filas]); y_i = np.array([float(f["roll"]) for f in filas])
    sg = -1 if np.corrcoef(x_i, y_i)[0, 1] < 0 else 1
    a3, b3, ea3, eb3, r3, s3 = ols(x_i, sg * y_i)
    if sg > 0 and all(f.get("roll_corr") for f in filas):
        rc = np.array([float(f["roll_corr"]) for f in filas])
        e = rc - x_i
        a4, b4, ea4, eb4, _, _ = ols(x_i, rc)
        L_rc = [f"- `RollCorr` (corrección de la S9) frente al inclinómetro: error medio {e.mean():+.2f}°, "
                f"máx. |{np.max(np.abs(e)):.2f}|°; recta {a4:.4f} (± {ea4:.4f}) · inclinómetro {b4:+.3f} (± {eb4:.3f})°. "
                f"Criterio T-IMU3: error < 0.5° → **{'PASA' if np.max(np.abs(e)) < 0.5 else 'NO PASA'}**."]
    else:
        L_rc = ["- `RollCorr` no se evalúa (sentido del roll invertido respecto de la S9, o columna ausente)."]
    L += ["\n## IMU de hoy frente al inclinómetro, 0–60°\n",
          f"- roll{' (signo invertido: IMU girado 180°)' if sg < 0 else ''} = {a3:.4f} (± {ea3:.4f}) · inclinómetro "
          f"{b3:+.3f} (± {eb3:.3f})°; std residual {s3:.3f}°, máx. |residuo| {np.max(np.abs(r3)):.3f}° ({len(x_i)} puntos)."] + L_rc

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    ax[0].axhline(0, color="#999", lw=1)
    for d, c in (("subida", "#2a78d6"), ("bajada", "#eb6834")):
        gg = [g for g in AGUJEROS if (d, g) in real]
        ax[0].plot(gg, [real[(d, g)] - g for g in gg], "o-", color=c, label=d)
    ax[0].set(xlabel="Agujero nominal (°)", ylabel="Real − nominal (°)", title="Error de los agujeros del arco")
    ax[0].legend(frameon=False)
    ax[1].axhline(0, color="#999", lw=1)
    ax[1].plot(xs_nom, r1, "s", color="#898781", label=f"S9 vs. nominal (a = {a1:.4f})")
    ax[1].plot(xs_real, r2, "o", color="#2a78d6", label=f"S9 vs. real (a = {a2:.4f})")
    ax[1].plot(x_i, r3, "^", color="#1aa37a", label=f"hoy vs. real (a = {a3:.4f})")
    ax[1].set(xlabel="Ángulo (°)", ylabel="Residuo de la recta (°)", title="Residuos")
    ax[1].legend(frameon=False, fontsize=9)
    for x in ax:
        x.spines[["top", "right"]].set_visible(False); x.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(base + "_graficas.png", dpi=130)
    L.append(f"\n![Gráficas]({os.path.basename(base)}_graficas.png)")
    open(base + "_resumen.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", default="COM7")
    p.add_argument("--sesion", default=None)
    p.add_argument("--incl", default="")
    p.add_argument("--incl_lectura", type=float, default=None)
    p.add_argument("--descartar", action="store_true")
    p.add_argument("--nota", default="")
    p.add_argument("--paso_deg", type=int, default=5, help="separación entre agujeros (5 o 10)")
    p.add_argument("--carpeta", default=CARPETA)
    p.add_argument("--analizar", default=None)
    a = p.parse_args()
    if a.analizar:
        analizar(a.analizar)
    elif a.sesion:
        paso(a)
    else:
        p.print_help()

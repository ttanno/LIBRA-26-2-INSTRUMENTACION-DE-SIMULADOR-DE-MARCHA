"""
Celda vs AMTI teniendo en cuenta la DIRECCIÓN de la carga (S15).

Pregunta: ¿cómo se desvía la lectura de la celda según el ángulo de la carga?
La AMTI da el vector completo (Fx, Fy, Fz); la celda da una sola lectura a lo
largo de su eje; el IMU (si se registró) da la inclinación del montaje.

Entradas
  --celda  _raw.log de log_integracion.py (test_integracion_sensores.ino: H = celda,
           I = BNO055, T = ToF)  o  CSV de registrar_celda.py (solo celda, sin IMU).
  --amti   Trial .bsf (lbf, lbf·in) o export .txt (N, N·m), 1000 Hz.

Qué calcula (solo con muestras casi estáticas: la AMTI varía < MAX_STD_N en 0.3 s)
  1. Alineación por correlación (Fz suavizada con la ventana del HX711, 87 ms).
  2. Ángulo de la carga respecto de la vertical, φ = atan(|Fxy| / Fz), y su azimut.
  3. Celda frente a Fz, frente a |F| y por tramos de φ.
  4. Eje efectivo de la celda: ajuste celda = a·Fz + bx·Fx + by·Fy + c. El vector
     (bx, by, a) es la dirección en la que la celda "mira" la fuerza: su inclinación
     θ = atan(√(bx²+by²)/a) y su azimut. Celda ≈ F·n̂ si el modelo axial vale.
  5. IMU: Δroll y Δpitch respecto del cero (¿se inclina el montaje al cargarlo?),
     y su relación con Fx y Fy.

Uso
  py analizar_angulo.py --celda <raw.log o .csv> --amti Trial000xx.bsf [--cero 2 10] [--nombre etiqueta]
"""
import argparse
import csv
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
GRAF = os.path.normpath(os.path.join(AQUI, "..", "graficos-S15"))
LBF, LBFIN = 4.44822, 0.1129848
FS = 1000.0
T_HX = 0.087
MIN_FZ = 30.0          # N: solo se analizan muestras con carga
MAX_STD_N = 3.0        # N: AMTI casi estática en la ventana de 0.3 s
MIN_SD_PHI = 3.0       # °: variación mínima del ángulo de la carga para separar Fz de Fx/Fy
BINS_PHI = [0, 4, 8, 12, 16, 20, 30, 90]
COL = dict(azul="#2a78d6", nar="#eb6834", aqua="#1baf7a", gris="#52514e", mor="#7a5bd6")


def w180(x):
    return (np.asarray(x) + 180.0) % 360.0 - 180.0


def leer_amti(ruta):
    if ruta.lower().endswith(".bsf"):
        b = open(ruta, "rb").read()
        n = (len(b) - 1920) // 48
        e = np.frombuffer(b[1920:1920 + n * 48], dtype="<f8").reshape(-1, 6).copy()
        e[:, :3] *= LBF
        e[:, 3:] *= LBFIN
        return e, "bsf (lbf → N)"
    filas = []
    for l in open(ruta, encoding="utf-8", errors="replace"):
        p = l.replace(",", " ").split()
        if len(p) >= 6:
            try:
                filas.append([float(x) for x in p[:6]])
            except ValueError:
                pass
    return np.array(filas), "txt (N)"


def leer_celda(ruta):
    """Devuelve dict con t (s, reloj del sensor o índice), F, e IMU opcional (ti, roll, pitch)."""
    if ruta.endswith(".csv"):
        r = list(csv.DictReader(open(ruta, encoding="utf-8")))
        F = np.array([float(x["force_N"]) for x in r])
        t = np.array([float(x["t_rel_s"]) for x in r])
        # las marcas de la PC llegan en paquetes: base de tiempo uniforme por índice
        t = np.linspace(t[0], t[-1], len(F))
        return dict(t=t, F=F, imu=None, fuente="registrar_celda.py (sin IMU)")
    H, I, T = [], [], []
    for l in open(ruta, encoding="utf-8", errors="replace"):
        p = l.rstrip("\n").split("\t")
        if len(p) != 2:
            continue
        q = p[1].split(",")
        try:
            if q[0] == "H" and len(q) == 5:
                H.append((int(q[2]) / 1e6, float(q[4])))
            elif q[0] == "I" and len(q) == 12 and q[4] == "1":
                I.append((int(q[2]) / 1e6, float(q[5]), float(q[6]), int(q[10])))
            elif q[0] == "T" and len(q) == 6 and q[5] == "0":
                T.append((int(q[2]) / 1e6, int(q[3]), float(q[4])))
        except ValueError:
            continue
    H = np.array(H)
    t0 = H[0, 0]
    out = dict(t=H[:, 0] - t0, F=H[:, 1], fuente="log_integracion.py (celda + IMU + ToF)", imu=None, tof=None)
    if I:
        I = np.array(I)
        out["imu"] = dict(t=I[:, 0] - t0, roll=I[:, 1], pitch=I[:, 2], acc=I[:, 3])
    if T:
        T = np.array(T)
        out["tof"] = {s: (T[T[:, 1] == s, 0] - t0, T[T[:, 1] == s, 2]) for s in (1, 2)}
    return out


def alinear(t, F, ta, fzs):
    def r_de(lag):
        a = np.interp(t + lag, ta, fzs, left=np.nan, right=np.nan)
        m = np.isfinite(a)
        return np.corrcoef(a[m], F[m])[0, 1] if m.sum() > 0.6 * len(t) else -2
    lags = np.arange(-t[-1], ta[-1], 0.05)
    rs = np.array([r_de(l) for l in lags])
    l0 = lags[np.argmax(rs)]
    fino = np.arange(l0 - 0.1, l0 + 0.1, 0.002)
    rf = np.array([r_de(l) for l in fino])
    return float(fino[np.argmax(rf)]), float(rf.max())


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--celda", required=True)
    ap.add_argument("--amti", required=True)
    ap.add_argument("--cero", nargs=2, type=float, default=None, metavar=("T0", "T1"),
                    help="ventana sin carga en el tiempo de la celda (s); por defecto, los 5 s más quietos antes de cargar")
    ap.add_argument("--nombre", default=None)
    a = ap.parse_args()
    rc = a.celda if os.path.isabs(a.celda) else os.path.join(AQUI, a.celda)
    ra = a.amti if os.path.isabs(a.amti) else os.path.join(AQUI, a.amti)
    nombre = a.nombre or os.path.splitext(os.path.basename(ra))[0]

    e, fmt = leer_amti(ra)
    ta = np.arange(len(e)) / FS
    k = int(T_HX * FS)
    sm = lambda x: np.convolve(x, np.ones(k) / k, mode="same")
    fx, fy, fz, mx, my = (sm(e[:, i]) for i in range(5))
    std_fz = np.sqrt(np.maximum(np.convolve(e[:, 2] ** 2, np.ones(300) / 300, "same") -
                                np.convolve(e[:, 2], np.ones(300) / 300, "same") ** 2, 0))
    c = leer_celda(rc)
    t, F = c["t"], c["F"]
    lag, r = alinear(t, F, ta, fz)
    g = lambda x: np.interp(t + lag, ta, x, left=np.nan, right=np.nan)
    FX, FY, FZ, MX, MY, SFZ = g(fx), g(fy), g(fz), g(mx), g(my), g(std_fz)

    # cero: ventana dada o los 5 s de menor carga y menor variación antes del primer tramo cargado
    if a.cero:
        mc = (t >= a.cero[0]) & (t < a.cero[1])
    else:
        i_carga = np.argmax(np.nan_to_num(FZ - np.nanmin(FZ)) > MIN_FZ)
        t_lim = t[i_carga] if i_carga > 0 else t[-1]
        best = None
        for t0 in np.arange(t[0], max(t[0] + 0.1, t_lim - 5), 0.5):
            m = (t >= t0) & (t < t0 + 5) & np.isfinite(FZ)
            if m.sum() < 10:
                continue
            s = np.nanstd(FZ[m]) + np.std(F[m])
            if best is None or s < best[0]:
                best = (s, t0)
        mc = (t >= best[1]) & (t < best[1] + 5)
    z = {n: np.nanmean(v[mc]) for n, v in (("F", F), ("FX", FX), ("FY", FY), ("FZ", FZ))}
    F0, FX, FY, FZ = F - z["F"], FX - z["FX"], FY - z["FY"], FZ - z["FZ"]
    Fxy = np.hypot(FX, FY)
    MAG = np.sqrt(Fxy ** 2 + FZ ** 2)
    phi = np.degrees(np.arctan2(Fxy, FZ))
    psi = np.degrees(np.arctan2(FY, FX))

    est = np.isfinite(FZ) & (FZ > MIN_FZ) & (SFZ < MAX_STD_N)
    n_est = int(est.sum())
    L = [f"# Celda vs AMTI según el ángulo de la carga — {nombre}\n",
         f"- Celda: `{os.path.basename(rc)}` ({c['fuente']}), {len(F)} muestras, {len(F)/(t[-1]-t[0]):.1f} Hz.",
         f"- AMTI: `{os.path.basename(ra)}` ({fmt}, {len(e)/FS:.0f} s). Alineación: **AMTI = celda + {lag:.3f} s**, r = {r:.4f}.",
         f"- Cero en t = {t[mc][0]:.1f}–{t[mc][-1]:.1f} s (celda {z['F']:+.2f} N; AMTI Fx {z['FX']:+.2f}, Fy {z['FY']:+.2f}, Fz {z['FZ']:+.2f} N).",
         f"- Muestras usadas: Fz > {MIN_FZ:.0f} N y AMTI casi estática (std de Fz < {MAX_STD_N:.0f} N en 0.3 s): **{n_est}** de {int(np.sum(FZ > MIN_FZ))} con carga.", ""]
    if n_est < 10:
        L.append("**Muy pocas muestras estáticas para analizar.**")
        print("\n".join(L))
        return

    def recta(x, y):
        p = np.polyfit(x, y, 1)
        return p, float(np.sqrt(np.mean((y - np.polyval(p, x)) ** 2)))
    pz, ez = recta(FZ[est], F0[est])
    pm, em = recta(MAG[est], F0[est])
    X = np.c_[FZ[est], FX[est], FY[est], np.ones(n_est)]
    # ¿se puede separar el efecto de Fx/Fy del de Fz? Hace falta que la dirección de la carga varíe
    Xs = X[:, :3] - X[:, :3].mean(0)
    Xs = Xs / np.where(Xs.std(0) == 0, 1, Xs.std(0))
    cond = float(np.linalg.cond(Xs))
    phi_sd = float(np.std(phi[est]))
    identificable = cond < 10 and phi_sd >= MIN_SD_PHI
    coef, *_ = np.linalg.lstsq(X, F0[est], rcond=None)
    aa, bx, by, cc = coef
    res_ax = F0[est] - X @ coef
    rmse_ax = float(np.sqrt(np.mean(res_ax ** 2)))
    nrm = np.sqrt(aa ** 2 + bx ** 2 + by ** 2)
    th_c = np.degrees(np.arctan2(np.hypot(bx, by), aa))
    az_c = np.degrees(np.arctan2(by, bx))
    proy = (aa * FZ + bx * FX + by * FY) / nrm      # componente de F sobre el eje efectivo (unitario)

    L += ["## 1. Dirección de la carga (AMTI)", "",
          f"- Ángulo respecto de la vertical φ: media {np.mean(phi[est]):.1f}°, rango {np.min(phi[est]):.1f}–{np.max(phi[est]):.1f}°; "
          f"azimut medio {np.degrees(np.arctan2(np.mean(FY[est]), np.mean(FX[est]))):.0f}° (0° = +X de la AMTI).", "",
          "## 2. ¿Con qué coincide la celda?", "",
          "| Referencia | Pendiente a | Ordenada (N) | RMSE (N) |", "|---|---|---|---|",
          f"| Fz (vertical) | {pz[0]:.4f} | {pz[1]:+.2f} | {ez:.2f} |",
          f"| \\|F\\| (magnitud total) | {pm[0]:.4f} | {pm[1]:+.2f} | {em:.2f} |",
          (f"| Eje efectivo (F·n̂, ajuste de 3 componentes) | {nrm:.4f} | {cc:+.2f} | {rmse_ax:.2f} |" if identificable
           else "| Eje efectivo (F·n̂) | — | — | — |"), "",
          (f"- Eje efectivo de la celda: celda = {aa:.4f}·Fz {bx:+.4f}·Fx {by:+.4f}·Fy {cc:+.2f} N → "
           f"**inclinado {th_c:.1f}° respecto de la vertical, azimut {az_c:.0f}°**, ganancia {nrm:.4f} "
           f"(número de condición {cond:.1f}, std de φ {phi_sd:.1f}°)." if identificable else
           f"- **Eje efectivo no identificable en esta prueba:** la dirección de la carga casi no cambió (std de φ {phi_sd:.1f}°, "
           f"número de condición {cond:.0f}), así que Fx, Fy y Fz suben juntos y no se puede separar su efecto. "
           f"Para medirlo hay que cargar a propósito con varios ángulos (p. ej. vertical, ~5°, ~10°, ~15°) o en varios azimuts. "
           f"Por lo mismo, con un ángulo casi fijo tampoco se distingue bien si la celda mide Fz o |F| "
           f"(a {np.mean(phi[est]):.0f}° difieren {100*(1/np.cos(np.radians(np.mean(phi[est])))-1):.1f} %)."),
          "- Si la celda fuera ideal y estuviera vertical: a = 1, bx = by = 0. Una inclinación del eje efectivo igual a la de la carga "
          "indica que la celda mide la magnitud (está alineada con la carga); bx, by grandes sin inclinación real del montaje indican "
          "sensibilidad lateral (carga fuera de eje, roce).", "",
          "## 3. Error por ángulo de la carga", "",
          "| φ (°) | n | Fz media (N) | Celda − Fz (%) | Celda − \\|F\\| (%)" + (" | Celda − F·n̂ (%) |" if identificable else " |"),
          "|---|---|---|---|---|" + ("---|" if identificable else "")]
    filas_phi = []
    for lo, hi in zip(BINS_PHI[:-1], BINS_PHI[1:]):
        m = est & (phi >= lo) & (phi < hi)
        if m.sum() < 5:
            continue
        ez_ = np.mean((F0[m] - FZ[m]) / FZ[m]) * 100
        em_ = np.mean((F0[m] - MAG[m]) / MAG[m]) * 100
        ep_ = np.mean((F0[m] - proy[m]) / proy[m]) * 100
        filas_phi.append((lo, hi, ez_, em_, ep_))
        L.append(f"| {lo}–{hi} | {m.sum()} | {np.mean(FZ[m]):.0f} | {ez_:+.1f} | {em_:+.1f} |" + (f" {ep_:+.1f} |" if identificable else ""))

    imu = c.get("imu")
    if imu is not None and len(imu["t"]) > 5:
        R = np.interp(t, imu["t"], np.unwrap(np.radians(imu["roll"])))
        P = np.interp(t, imu["t"], np.unwrap(np.radians(imu["pitch"])))
        dR = np.degrees(R - np.mean(R[mc]))
        dP = np.degrees(P - np.mean(P[mc]))
        cr = np.polyfit(MAG[est], dR[est], 1)    # °/N frente a la magnitud de la carga
        cp = np.polyfit(MAG[est], dP[est], 1)
        tilt = np.hypot(dR, dP)
        L += ["", "## 4. Inclinación del montaje (IMU)", "",
              f"- Cero del IMU: roll {np.degrees(np.mean(R[mc])):.2f}°, pitch {w180(np.degrees(np.mean(P[mc]))):.2f}° "
              f"(calibración del acelerómetro durante la prueba: {int(np.min(imu['acc']))}–{int(np.max(imu['acc']))}).",
              f"- Con carga: Δroll {np.mean(dR[est]):+.2f}° (rango {np.min(dR[est]):+.2f} a {np.max(dR[est]):+.2f}), "
              f"Δpitch {np.mean(dP[est]):+.2f}° (rango {np.min(dP[est]):+.2f} a {np.max(dP[est]):+.2f}); "
              f"inclinación máx {np.max(tilt[est]):.2f}°.",
              f"- Inclinación del montaje por carga: Δroll {cr[0]*100:+.2f}°/100 N, Δpitch {cp[0]*100:+.2f}°/100 N "
              f"(recta frente a |F|). Si no es ~0, el montaje cede (holgura de las varillas, flexión del PLA o de la base).",
              "- Compara la inclinación del montaje con la del eje efectivo (sección 2): si coinciden, la celda sigue al montaje; "
              "si el montaje casi no se inclina y el eje efectivo sí, la desviación viene de la carga lateral sobre la celda/varillas.",
              "- Para pasar Δroll/Δpitch a los ejes X/Y de la AMTI hace falta saber cómo está orientado el IMU respecto de la plataforma "
              "(anótalo en cada prueba)."]
    else:
        dR = dP = None
        L += ["", "## 4. Inclinación del montaje (IMU)", "",
              "- Sin datos del IMU en este registro (registrar con `test_integracion_sensores.ino` y `log_integracion.py`)."]
    txt = "\n".join(L) + "\n"
    out_md = os.path.join(AQUI, f"resumen_angulo_{nombre}.md")
    open(out_md, "w", encoding="utf-8").write(txt)
    print(txt)

    # ---- gráficas ----------------------------------------------------------
    fig = plt.figure(figsize=(13, 9))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.3, 0.8, 1.2])
    a1 = fig.add_subplot(gs[0, :])
    a1.plot(t, FZ, color=COL["nar"], lw=0.9, label="AMTI Fz")
    a1.plot(t, MAG, color=COL["mor"], lw=0.8, ls="--", label="AMTI |F|")
    a1.plot(t, np.hypot(FX, FY), color=COL["gris"], lw=0.8, label="AMTI horizontal √(Fx²+Fy²)")
    a1.plot(t, F0, color=COL["azul"], lw=1.0, label="celda")
    a1.set_ylabel("N"); a1.grid(alpha=0.3); a1.legend(frameon=False, fontsize=8, ncol=4)
    a1.set_title(f"{nombre}: celda y AMTI alineadas (r = {r:.4f})")
    a2 = fig.add_subplot(gs[1, :], sharex=a1)
    a2.plot(t, np.where(FZ > MIN_FZ, phi, np.nan), color=COL["nar"], lw=0.9, label="φ carga (AMTI)")
    if dR is not None:
        a2.plot(t, dR, color=COL["aqua"], lw=0.9, label="Δroll IMU")
        a2.plot(t, dP, color=COL["mor"], lw=0.9, label="Δpitch IMU")
    a2.set_ylabel("°"); a2.set_xlabel("t de la celda (s)"); a2.grid(alpha=0.3); a2.legend(frameon=False, fontsize=8, ncol=3)
    a3 = fig.add_subplot(gs[2, 0])
    sc = a3.scatter(phi[est], (F0[est] - FZ[est]) / FZ[est] * 100, c=FZ[est], s=8, cmap="viridis", label="celda − Fz")
    a3.scatter(phi[est], (F0[est] - MAG[est]) / MAG[est] * 100, s=6, marker="x", color=COL["gris"], alpha=0.6, label="celda − |F|")
    phis = np.linspace(0, max(1, np.max(phi[est])), 50)
    a3.plot(phis, (1 / np.cos(np.radians(phis)) - 1) * 100, color=COL["nar"], lw=1, label="si la celda midiera |F|")
    a3.axhline(0, color=COL["gris"], lw=0.8)
    a3.set_xlabel("φ: ángulo de la carga respecto de la vertical (°)"); a3.set_ylabel("Error (%)")
    a3.grid(alpha=0.3); a3.legend(frameon=False, fontsize=7)
    fig.colorbar(sc, ax=a3, label="Fz (N)")
    a4 = fig.add_subplot(gs[2, 1])
    a4.plot(FZ[est], F0[est], ".", ms=3, color=COL["azul"], label="vs Fz")
    a4.plot(MAG[est], F0[est], ".", ms=3, color=COL["mor"], alpha=0.5, label="vs |F|")
    mmax = np.nanmax(MAG[est])
    a4.plot([0, mmax], [0, mmax], "--", color=COL["gris"], lw=0.8)
    a4.set_xlabel("AMTI (N)"); a4.set_ylabel("Celda (N)"); a4.grid(alpha=0.3); a4.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    os.makedirs(GRAF, exist_ok=True)
    gp = os.path.join(GRAF, f"angulo_{nombre}.png")
    fig.savefig(gp, dpi=140)
    print("->", out_md, "\n->", gp)


if __name__ == "__main__":
    main()

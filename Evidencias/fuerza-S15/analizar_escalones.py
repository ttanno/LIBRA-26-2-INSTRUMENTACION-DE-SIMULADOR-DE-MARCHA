"""
Celda (HX711) frente a la AMTI en escalones de carga y descarga (S15).

Entradas:
  - celda: CSV de registrar_celda.py (modo ciclos --fases) con las fases
      cero | g1 (golpe de sincronización) | base | c1..cN (subida) | d1..dM (bajada) | fin0 | g2 | fin
  - AMTI: export .txt (6 columnas Fx Fy Fz Mx My Mz, N y N·m) o .bsf (lbf, lbf·in), 1000 Hz.

Pasos:
  1. Alinea la AMTI con la celda por correlación (AMTI suavizada con la ventana
     de integración del HX711, 87 ms) y comprueba la alineación con los dos golpes.
  2. Cero de las dos en la fase "cero" (después de la tara).
  3. En cada escalón usa los últimos VENTANA_S segundos (la carga ya quieta):
     media de la celda y de la AMTI promediada en la ventana de cada muestra.
  4. Rectas celda = a · AMTI + b en subida, bajada y juntas; histéresis a igual
     carga; zona muerta; cero al final.

Uso:
  py analizar_escalones.py --sesion fuerza_<fecha> --nombre e1_escalones --amti Trial00550.txt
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
LBF = 4.44822
FS_AMTI = 1000.0
T_HX = 0.087                 # período de integración del HX711 a 10 SPS
VENTANA_S = 5.0              # últimos s de cada escalón
MAX_STD_AMTI = 5.0           # N: escalón "quieto" si la AMTI varía menos que esto en la ventana
# objetivos (propuestos para la validación; ajustar con el asesor)
OBJ_PEND = 0.02              # |a − 1| ≤ 2 %
OBJ_HIST_PCT = 2.0           # histéresis máx ≤ 2 % de la carga máxima
OBJ_CERO_N = 1.0             # cero al final dentro de ±1 N
COL = dict(azul="#2a78d6", nar="#eb6834", aqua="#1baf7a", gris="#52514e")


def leer_amti(ruta):
    if ruta.lower().endswith(".bsf"):
        b = open(ruta, "rb").read()
        n = (len(b) - 1920) // 48
        e = np.frombuffer(b[1920:1920 + n * 48], dtype="<f8").reshape(-1, 6)
        return e[:, 2] * LBF, "bsf (lbf → N)"
    filas = []
    with open(ruta, encoding="utf-8", errors="replace") as f:
        for l in f:
            p = [x for x in l.replace(",", " ").replace("\t", " ").split() if x]
            if len(p) < 6:
                continue
            try:
                filas.append([float(x) for x in p[:6]])
            except ValueError:
                continue
    e = np.array(filas)
    return e[:, 2], "txt (N)"


def leer_celda(base):
    with open(base + ".csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    t = np.array([float(x["t_rel_s"]) for x in r])
    F = np.array([float(x["force_N"]) for x in r])
    lims = {}
    with open(base + ".log", encoding="utf-8") as f:
        for l in f:
            if l.startswith("# fases"):
                for item in l.split(":", 1)[1].split(";"):
                    n, rango = item.split()
                    a, b = rango.split("-")
                    lims[n] = (float(a), float(b))
    return t, F, lims


def alinear(t, F, ta, fz):
    k = int(T_HX * FS_AMTI)
    fzs = np.convolve(fz, np.ones(k) / k, mode="same")
    span = ta[-1] - (t[-1] - t[0])
    def r_de(lag):
        a = np.interp(t + lag, ta, fzs, left=np.nan, right=np.nan)
        m = np.isfinite(a)
        if m.sum() < 0.8 * len(t):
            return -2
        return np.corrcoef(a[m], F[m])[0, 1]
    lags = np.arange(-t[0] - 30, span + 30, 0.05)
    rs = np.array([r_de(l) for l in lags])
    l0 = lags[np.argmax(rs)]
    fino = np.arange(l0 - 0.1, l0 + 0.1, 0.002)
    rf = np.array([r_de(l) for l in fino])
    return float(fino[np.argmax(rf)]), float(rf.max()), fzs


def pico(t, x, t0, t1):
    m = (t >= t0) & (t < t1)
    if m.sum() < 3:
        return np.nan
    i = np.argmax(x[m])
    return float(t[m][i])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sesion", required=True)
    ap.add_argument("--nombre", default="e1_escalones")
    ap.add_argument("--amti", required=True, help="ruta al Trial (.txt en N o .bsf en lbf)")
    a = ap.parse_args()
    base = os.path.join(AQUI, f"{a.sesion}_{a.nombre}")
    ruta_amti = a.amti if os.path.isabs(a.amti) else os.path.join(AQUI, a.amti)
    t, F, lims = leer_celda(base)
    fz, fmt = leer_amti(ruta_amti)
    ta = np.arange(len(fz)) / FS_AMTI
    lag, r, fzs = alinear(t, F, ta, fz)

    # comprobación con los golpes
    golpes = []
    for g in ("g1", "g2"):
        if g in lims:
            t0, t1 = lims[g]
            tc = pico(t, F, t0 - 1, t1 + 1)
            tA = pico(ta, fz, tc + lag - 1.5, tc + lag + 1.5) if np.isfinite(tc) else np.nan
            golpes.append((g, tc, tA - lag - tc if np.isfinite(tA) else np.nan))

    # AMTI promediada en la ventana de integración de cada muestra de la celda
    def amti_en(tt):
        out = np.empty(len(tt))
        for i, x in enumerate(tt):
            m = (ta > x + lag - T_HX) & (ta <= x + lag)
            out[i] = fz[m].mean() if m.any() else np.nan
        return out
    A = amti_en(t)

    # ceros
    c0, c1 = lims["cero"]
    mc = (t >= c0 + 4) & (t < c1)        # la tara se envía al inicio de "cero"
    zA = np.nanmean(A[mc])
    zF = F[mc].mean()
    A0, F0 = A - zA, F - zF

    esc = []
    for n, (e0, e1) in sorted(lims.items(), key=lambda kv: kv[1][0]):
        if not (n[0] in "cd" and n[1:].isdigit()):
            continue
        m = (t >= e1 - VENTANA_S) & (t < e1)
        if m.sum() < 5:
            continue
        sA = np.nanstd(A0[m])
        esc.append(dict(fase=n, dir="subida" if n[0] == "c" else "bajada", A=np.nanmean(A0[m]), F=F0[m].mean(),
                        sA=sA, sF=F0[m].std(), quieto=sA <= MAX_STD_AMTI))
    fmax = max(e["A"] for e in esc)

    def recta(lst):
        x = np.array([e["A"] for e in lst])
        y = np.array([e["F"] for e in lst])
        if len(x) < 3:
            return np.nan, np.nan, np.nan
        p = np.polyfit(x, y, 1)
        return p[0], p[1], float(np.sqrt(np.mean((y - np.polyval(p, x)) ** 2)))
    q = [e for e in esc if e["quieto"] and e["A"] > 0.05 * fmax]
    sub = [e for e in q if e["dir"] == "subida"]
    baj = [e for e in q if e["dir"] == "bajada"]
    rs, rb, rt = recta(sub), recta(baj), recta(q)
    # histéresis: error (celda − AMTI) en bajada menos subida, interpolado a los niveles de la subida
    hist = []
    if len(sub) > 1 and len(baj) > 1:
        xs = np.array([e["A"] for e in sub]); es = np.array([e["F"] - e["A"] for e in sub])
        xb = np.array([e["A"] for e in baj]); eb = np.array([e["F"] - e["A"] for e in baj])
        o = np.argsort(xb)
        for x, e in zip(xs, es):
            if xb.min() <= x <= xb.max():
                hist.append((x, np.interp(x, xb[o], eb[o]) - e))
    hmax = max((abs(h) for _, h in hist), default=np.nan)
    # zona muerta: escalones de subida donde la celda marca < 25 % de la AMTI
    muerta = [e["A"] for e in esc if e["dir"] == "subida" and e["A"] > 5 and e["F"] < 0.25 * e["A"]]
    # cero al final
    cero_fin = np.nan
    if "fin0" in lims:
        f0, f1 = lims["fin0"]
        mf = (t >= f0 + 3) & (t < f1)
        cero_fin = (F0[mf].mean(), np.nanmean(A0[mf]))

    ok_p = abs(rt[0] - 1) <= OBJ_PEND
    ok_h = np.isfinite(hmax) and hmax <= OBJ_HIST_PCT / 100 * fmax
    ok_z = not muerta
    ok_c = isinstance(cero_fin, tuple) and abs(cero_fin[0] - cero_fin[1]) <= OBJ_CERO_N

    L = [f"# Celda vs AMTI en escalones — {a.sesion}_{a.nombre}\n",
         f"- AMTI: `{os.path.basename(ruta_amti)}` ({fmt}, {len(fz)/FS_AMTI:.1f} s). Celda: {len(t)} muestras, "
         f"{len(t)/(t[-1]-t[0]):.2f} Hz, `force_N` del ESP32.",
         f"- Alineación por correlación: **AMTI = celda + {lag:.3f} s**, r = {r:.4f}.",
         ]
    for g, tc, d in golpes:
        L.append(f"- Golpe {g}: celda en t = {tc:.2f} s; diferencia con la AMTI tras alinear {d*1000:+.0f} ms "
                 f"(resolución de la celda ~{T_HX*1000:.0f} ms)" if np.isfinite(d) else f"- Golpe {g}: no detectado")
    L += [f"- Cero (fase \"cero\", tras la tara): celda {zF:+.3f} N, AMTI {zA:+.3f} N (se restan los dos).",
          f"- Escalones: se usan los últimos {VENTANA_S:.0f} s; quieto si std AMTI ≤ {MAX_STD_AMTI:.0f} N. "
          f"Carga máx {fmax:.0f} N.", "",
          "| Escalón | AMTI (N) | Celda (N) | Celda − AMTI (N) | Error (%) | Std AMTI (N) | Std celda (N) | Usado |",
          "|---|---|---|---|---|---|---|---|"]
    for e in esc:
        pct = f"{(e['F']-e['A'])/e['A']*100:+.1f}" if e["A"] > 5 else "—"
        L.append(f"| {e['fase']} | {e['A']:.1f} | {e['F']:.1f} | {e['F']-e['A']:+.1f} | {pct} | {e['sA']:.2f} | "
                 f"{e['sF']:.2f} | {'sí' if e in q else 'no'} |")
    L += ["", "## Rectas celda = a · AMTI + b", "",
          f"- Subida: a = **{rs[0]:.4f}**, b = {rs[1]:+.2f} N, RMSE {rs[2]:.2f} N ({len(sub)} escalones)",
          f"- Bajada: a = **{rb[0]:.4f}**, b = {rb[1]:+.2f} N, RMSE {rb[2]:.2f} N ({len(baj)} escalones)",
          f"- Todo: a = **{rt[0]:.4f}**, b = {rt[1]:+.2f} N, RMSE {rt[2]:.2f} N", "",
          "## Histéresis, zona muerta y cero", "",
          f"- Histéresis (error en bajada − error en subida, a igual AMTI): máx **{hmax:.1f} N** "
          f"({hmax/fmax*100:.1f} % de la carga máx)" if np.isfinite(hmax) else "- Histéresis: sin datos suficientes",
          f"- Zona muerta: " + (f"la celda marca < 25 % de la AMTI en {', '.join(f'{x:.0f}' for x in muerta)} N" if muerta else "ninguna"),
          (f"- Cero al final (fase fin0): celda {cero_fin[0]:+.2f} N, AMTI {cero_fin[1]:+.2f} N"
           if isinstance(cero_fin, tuple) else "- Cero al final: sin fase fin0"), "",
          "## Frente a los objetivos propuestos", "",
          f"- |a − 1| ≤ {OBJ_PEND*100:.0f} %: {'sí' if ok_p else 'no'} ({(rt[0]-1)*100:+.1f} %)",
          f"- Histéresis ≤ {OBJ_HIST_PCT:.0f} % de la carga máx: {'sí' if ok_h else 'no'}",
          f"- Sin zona muerta: {'sí' if ok_z else 'no'}",
          f"- Cero final celda − AMTI ≤ ±{OBJ_CERO_N:.0f} N: {'sí' if ok_c else 'no'}", "",
          "Comparación con P-34 (S14, varillas Ø12 con roce): zona muerta hasta ~40 N, histéresis 35–40 N, "
          "pendiente 1.31 en subida y 1.19 en bajada, cero final +3.3 N."]
    txt = "\n".join(L) + "\n"
    with open(os.path.join(AQUI, f"resumen_{a.sesion}_{a.nombre}.md"), "w", encoding="utf-8") as fo:
        fo.write(txt)
    print(txt)

    fig = plt.figure(figsize=(12, 7.5))
    g = fig.add_gridspec(2, 2, height_ratios=[1.2, 1])
    a1 = fig.add_subplot(g[0, :])
    a1.plot(ta - lag, fzs - zA, color=COL["nar"], lw=0.8, label="AMTI (alineada)")
    a1.plot(t, F0, color=COL["azul"], lw=0.9, label="celda")
    a1.set_xlim(t[0], t[-1])
    a1.set_xlabel("t celda (s)"); a1.set_ylabel("Fz (N)"); a1.grid(alpha=0.3); a1.legend(frameon=False)
    a1.set_title(f"Celda y AMTI alineadas (r = {r:.4f})")
    a2 = fig.add_subplot(g[1, 0])
    for lst, c, lab in ((sub, COL["azul"], "subida"), (baj, COL["nar"], "bajada")):
        a2.plot([e["A"] for e in lst], [e["F"] for e in lst], "o-", color=c, ms=4, lw=0.8, label=lab)
    a2.plot([0, fmax], [0, fmax], "--", color=COL["gris"], lw=0.8, label="ideal")
    a2.set_xlabel("AMTI (N)"); a2.set_ylabel("Celda (N)"); a2.grid(alpha=0.3); a2.legend(frameon=False, fontsize=8)
    a2.set_title(f"a = {rt[0]:.4f}")
    a3 = fig.add_subplot(g[1, 1])
    for lst, c in ((sub, COL["azul"]), (baj, COL["nar"])):
        a3.plot([e["A"] for e in lst], [e["F"] - e["A"] for e in lst], "o-", color=c, ms=4, lw=0.8)
    a3.axhline(0, color=COL["gris"], lw=0.8)
    a3.set_xlabel("AMTI (N)"); a3.set_ylabel("Celda − AMTI (N)"); a3.grid(alpha=0.3)
    a3.set_title("Error por escalón")
    fig.tight_layout()
    os.makedirs(GRAF, exist_ok=True)
    gpath = os.path.join(GRAF, f"escalones_{a.sesion}_{a.nombre}.png")
    fig.savefig(gpath, dpi=150)
    print("->", gpath)


if __name__ == "__main__":
    main()

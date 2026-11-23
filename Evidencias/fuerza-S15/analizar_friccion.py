"""
Prueba de roce del adaptador (placa café + 4 varillas Ø11 con anillos) sobre la celda — S15 (repetición de P-33).

Lee los CSV de registrar_celda.py (modo ciclos con --fases), sesión friccion_20261117:
  p1_asentamiento_tara : 60 s de asentamiento, "t", 20 s
  p2_adaptador         : ref0 (adaptador puesto) + 3 × (sinA levantado 15 s, conA puesto 15 s)
  p3_pesa              : ref0 (sin pesa) + 3 × (conP pesa 15 s, sinP sin pesa 15 s)
  p4_deriva            : 60 s sin carga extra (adaptador puesto)
En cada tramo se descartan los primeros 2 s.
Escribe resumen_friccion.md aquí y una gráfica en ../graficos-S15/.

Uso: py analizar_friccion.py [--sesion friccion_20261117]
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
G = 9.80665
K = 0.00023001                   # N/cuenta (C-39)
MASA_ADAP_KG = 0.409               # P-32 (varillas Ø12); con las Ø11 se pasa con --masa-adaptador
F_ADAP = MASA_ADAP_KG * G
F_PESA = 2.246 * G               # 22.026 N (P-28)
DESCARTE = 2.0
TOL_ADAP = 0.03                  # ±3 % para el caso (a)
TOL_CERO = 0.05                  # ±0.05 N para el caso (a)
P29_CERO, P30_ASENT = -0.40, -0.25

COL_AZUL, COL_NARANJA, COL_AQUA, COL_GRIS, TINTA = "#2a78d6", "#eb6834", "#1baf7a", "#52514e", "#0b0b0b"


def cargar(ruta_base):
    with open(ruta_base + ".csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    tu = np.array([float(x["pc_time_unix_s"]) for x in r])
    tr = np.array([float(x["t_rel_s"]) for x in r])
    raw = np.array([int(x["raw_code"]) for x in r], dtype=float)
    lims, tara = {}, None
    with open(ruta_base + ".log", encoding="utf-8") as f:
        for l in f:
            if l.startswith("# fases"):
                for item in l.split(":", 1)[1].split(";"):
                    n, rango = item.split()
                    a, b = rango.split("-")
                    lims[n] = (float(a), float(b))
            if "Tara guardada" in l:
                tara = float(l.split(":")[-1].split()[0])
    return dict(tu=tu, tr=tr, raw=raw, lims=lims, tara=tara)


def tramo(d, n, f):
    a, b = d["lims"][n]
    m = (d["tr"] >= a + DESCARTE) & (d["tr"] < b)
    return f[m].mean(), f[m].std(), int(m.sum()), m


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sesion", required=True)
    ap.add_argument("--masa-adaptador", type=float, default=MASA_ADAP_KG, help="kg: adaptador + varillas + anillos (balanza)")
    a = ap.parse_args()
    global F_ADAP
    F_ADAP = a.masa_adaptador * G
    base = lambda n: os.path.join(AQUI, f"{a.sesion}_{n}")
    d1, d2, d3, d4 = (cargar(base(n)) for n in ("p1_asentamiento_tara", "p2_adaptador", "p3_pesa", "p4_deriva"))
    tara = d1["tara"]
    for d in (d1, d2, d3, d4):
        d["f"] = (d["raw"] - tara) * K
    L = ["# Prueba de roce del adaptador sobre la celda — S15 (varillas Ø11, repetición de P-33)\n",
         f"Factor {K} N/cuenta (C-39, sin recalibrar). Tara del paso 1: {tara:.0f} cuentas, "
         f"con el adaptador montado. Referencias: adaptador {F_ADAP:.2f} N ({F_ADAP / G * 1000:.0f} g), pesa {F_PESA:.2f} N "
         f"(2246 g, P-28). Se descartan los primeros {DESCARTE:.0f} s de cada tramo.\n"]

    # --- paso 1 -------------------------------------------------------------
    asent_m, asent_s, _, ma = tramo(d1, "asent", d1["f"])
    p1 = np.polyfit(d1["tr"][ma], d1["f"][ma], 1)
    t_m, t_s, t_n, mt = tramo(d1, "tara", d1["f"])
    mt = mt & (d1["tr"] >= d1["lims"]["tara"][0] + 2.5)    # después del promedio de la tara
    L.append("## Paso 1: asentamiento y tara\n")
    L.append(f"- Asentamiento (60 s, antes de la tara, respecto de la tara nueva): media {asent_m:+.3f} N, "
             f"pendiente {p1[0] * 60:+.3f} N/min")
    L.append(f"- 20 s después de la tara: media {d1['f'][mt].mean():+.3f} N, std {d1['f'][mt].std():.3f} N\n")

    # --- paso 2 -------------------------------------------------------------
    f2 = d2["f"]
    ceros2 = [tramo(d2, n, f2)[0] for n in ("ref0", "conA1", "conA2", "conA3")]
    L.append("## Paso 2: adaptador levantado / puesto (3 ciclos)\n")
    L.append(f"| Ciclo | Cero antes (N) | Sin adaptador (N) | Std (N) | Cero después (N) | Δcero (N) | Lectura neta (N) | Error vs −{F_ADAP:.2f} N |")
    L.append("|---|---|---|---|---|---|---|---|")
    netas2, dceros2 = [], []
    for i in range(1, 4):
        m_, s_, _, _ = tramo(d2, f"sinA{i}", f2)
        c0, c1 = ceros2[i - 1], ceros2[i]
        neta = m_ - (c0 + c1) / 2
        netas2.append(neta)
        dceros2.append(c1 - c0)
        L.append(f"| {i} | {c0:+.3f} | {m_:+.3f} | {s_:.3f} | {c1:+.3f} | {c1 - c0:+.3f} | {neta:+.3f} | "
                 f"{neta + F_ADAP:+.3f} N ({(-neta / F_ADAP - 1) * 100:+.1f} %) |")
    netas2 = np.array(netas2)
    L.append(f"\n- Media sin adaptador (neta): **{netas2.mean():+.3f} N** frente a −{F_ADAP:.2f} N → "
             f"error {netas2.mean() + F_ADAP:+.3f} N ({(-netas2.mean() / F_ADAP - 1) * 100:+.1f} %); "
             f"std entre ciclos {netas2.std(ddof=1):.3f} N")
    L.append(f"- Cero con el adaptador: " + ", ".join(f"{c:+.3f}" for c in ceros2) + " N\n")

    # --- paso 3 -------------------------------------------------------------
    f3 = d3["f"]
    ceros3 = [tramo(d3, n, f3)[0] for n in ("ref0", "sinP1", "sinP2", "sinP3")]
    L.append("## Paso 3: pesa puesta / quitada (3 ciclos)\n")
    L.append("| Ciclo | Cero antes (N) | Con pesa (N) | Std (N) | Error abs. | Cero después (N) | Δcero (N) | Neta (N) | Error neto |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    medias3, netas3, dceros3 = [], [], []
    for i in range(1, 4):
        m_, s_, _, _ = tramo(d3, f"conP{i}", f3)
        c0, c1 = ceros3[i - 1], ceros3[i]
        neta = m_ - (c0 + c1) / 2
        medias3.append(m_)
        netas3.append(neta)
        dceros3.append(c1 - c0)
        L.append(f"| {i} | {c0:+.3f} | {m_:.3f} | {s_:.3f} | {(m_ / F_PESA - 1) * 100:+.2f} % | {c1:+.3f} | "
                 f"{c1 - c0:+.3f} | {neta:.3f} | {(neta / F_PESA - 1) * 100:+.2f} % |")
    medias3, netas3 = np.array(medias3), np.array(netas3)
    L.append(f"\n- Media con pesa: **{medias3.mean():.3f} N** ({(medias3.mean() / F_PESA - 1) * 100:+.2f} %); "
             f"neta {netas3.mean():.3f} N ({(netas3.mean() / F_PESA - 1) * 100:+.2f} %)")
    L.append(f"- Repetibilidad entre ciclos: std {medias3.std(ddof=1):.3f} N "
             f"({medias3.std(ddof=1) / F_PESA * 100:.2f} %); neta {netas3.std(ddof=1):.3f} N")
    L.append(f"- Cero sin pesa: " + ", ".join(f"{c:+.3f}" for c in ceros3) + " N\n")

    # --- paso 4 -------------------------------------------------------------
    f4 = d4["f"]
    a4, b4 = d4["lims"]["deriva"]
    m4 = (d4["tr"] >= a4 + DESCARTE) & (d4["tr"] < b4)
    t4, y4 = d4["tr"][m4], f4[m4]
    p4 = np.polyfit(t4, y4, 1)
    ini4 = y4[t4 < t4[0] + 10].mean()
    fin4 = y4[t4 > t4[-1] - 10].mean()
    L.append("## Paso 4: 60 s sin carga extra\n")
    L.append(f"- Primeros 10 s {ini4:+.3f} N → últimos 10 s {fin4:+.3f} N (cambio {fin4 - ini4:+.3f} N); "
             f"pendiente {p4[0] * 60:+.3f} N/min; std {y4.std():.3f} N\n")

    # --- histéresis y veredicto ----------------------------------------------
    todos_d = np.array(dceros2 + dceros3)
    cero_final = fin4
    L.append("## Histéresis del cero\n")
    L.append(f"- Δcero por ciclo, adaptador: " + ", ".join(f"{x:+.3f}" for x in dceros2) + " N")
    L.append(f"- Δcero por ciclo, pesa: " + ", ".join(f"{x:+.3f}" for x in dceros3) + " N")
    L.append(f"- Cero acumulado desde la tara: después del paso 2 {ceros2[-1]:+.3f} N, después del paso 3 "
             f"{ceros3[-1]:+.3f} N, al final del paso 4 {cero_final:+.3f} N")
    L.append(f"- Comparación: en P-29 el cero quedó en {P29_CERO:+.2f} N tras la primera descarga (22 N) y en "
             f"P-30 la lectura con carga bajó ~{P30_ASENT:+.2f} N en el primer minuto.\n")

    adap_ok = abs(-netas2.mean() / F_ADAP - 1) <= TOL_ADAP
    cero_ok = np.all(np.abs(todos_d) <= TOL_CERO) and abs(cero_final) <= TOL_CERO
    adap_bajo = -netas2.mean() < F_ADAP * (1 - TOL_ADAP)
    sistematico = (np.all(todos_d < -TOL_CERO) or np.all(todos_d > TOL_CERO)
                   or np.all(np.array(dceros3) < -TOL_CERO) or np.all(np.array(dceros3) > TOL_CERO))
    if adap_ok and cero_ok:
        ver = "a"
        txt = (f"**(a) Sin roce.** El adaptador da −{F_ADAP:.2f} N dentro de ±3 % y el cero vuelve dentro de ±0.05 N en cada "
               "ciclo → el −0.40 N de P-29 fue asentamiento de la celda (o del montaje sin el adaptador), no roce de "
               "las varillas. Se puede recalibrar con el adaptador montado.")
    elif adap_bajo or sistematico:
        ver = "b"
        txt = ("**(b) Roce.** " + (f"El adaptador da menos de {F_ADAP:.2f} N. " if adap_bajo else "") +
               ("El cero se corre de forma sistemática con cada ciclo. " if sistematico else "") +
               "Recomendación: alinear las varillas o agrandar los agujeros de la base y repetir `k2.246` con el "
               "adaptador montado.")
    else:
        ver = "c"
        txt = "**(c) No concluyente.** Ver la tabla: algún criterio queda fuera de tolerancia sin un patrón claro."
    L.append("## Veredicto\n")
    L.append(f"- Adaptador dentro de ±3 %: {'sí' if adap_ok else 'no'}; cero dentro de ±0.05 N en todos los ciclos "
             f"y al final: {'sí' if cero_ok else 'no'}; corrimiento sistemático: {'sí' if sistematico else 'no'}")
    L.append(f"- {txt}\n")

    with open(os.path.join(AQUI, f"resumen_{a.sesion}.md"), "w", encoding="utf-8") as fo:
        fo.write("\n".join(L) + "\n")
    print("\n".join(L))

    # --- gráfica -----------------------------------------------------------------
    t0 = d1["tu"][0]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": COL_GRIS})
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7.5), gridspec_kw={"height_ratios": [2, 1.3]})
    nombres = ["1 · tara", "2 · adaptador", "3 · pesa", "4 · deriva"]
    for d, nom in zip((d1, d2, d3, d4), nombres):
        x = d["tu"] - t0
        ax1.plot(x, d["f"], color=COL_GRIS, lw=1)
        ax1.text(x[0], 24.5, nom, color=TINTA, fontsize=9)
    for nivel, etq, c in ((0, "0 N", COL_GRIS), (-F_ADAP, f"−{F_ADAP:.2f} N (sin adaptador)", COL_NARANJA),
                          (F_PESA, f"+{F_PESA:.2f} N (pesa)", COL_AZUL)):
        ax1.axhline(nivel, color=c, lw=1, ls="--")
        ax1.text(ax1.get_xlim()[1] if False else (d4["tu"][-1] - t0), nivel + 0.4, etq, ha="right",
                 va="bottom", color=TINTA, fontsize=9)
    ax1.set_ylim(-7, 26.5)
    ax1.set_ylabel("Fuerza (N)")
    ax1.set_xlabel("Tiempo desde el inicio del paso 1 (s)")
    ax1.set_title("Roce del adaptador: serie completa con los niveles esperados", loc="left", fontsize=10)

    # panel inferior: ceros (media de cada tramo sin carga extra)
    pts = []
    for d, ns in ((d2, ("ref0", "conA1", "conA2", "conA3")), (d3, ("ref0", "sinP1", "sinP2", "sinP3"))):
        for n in ns:
            m_, _, _, msk = tramo(d, n, d["f"])
            pts.append((d["tu"][msk].mean() - t0, m_, d is d2))
    ax2.axhspan(-TOL_CERO, TOL_CERO, color=COL_GRIS, alpha=0.12, lw=0)
    ax2.axhline(0, color=COL_GRIS, lw=0.8)
    xa = [p[0] for p in pts if p[2]]
    ya = [p[1] for p in pts if p[2]]
    xp = [p[0] for p in pts if not p[2]]
    yp = [p[1] for p in pts if not p[2]]
    ax2.plot(xa, ya, "o-", color=COL_NARANJA, lw=2, ms=8, label="Cero con el adaptador puesto (paso 2)")
    ax2.plot(xp, yp, "s-", color=COL_AZUL, lw=2, ms=8, label="Cero sin pesa (paso 3)")
    x4 = d4["tu"][m4] - t0
    ax2.plot(x4, y4, color=COL_AQUA, lw=1.5, label="Paso 4 (60 s)")
    ax2.set_ylabel("Cero (N)")
    ax2.set_xlabel("Tiempo desde el inicio del paso 1 (s)")
    ax2.set_title("Cero entre ciclos (banda gris: ±0.05 N)", loc="left", fontsize=10)
    ax2.legend(frameon=False, fontsize=9, loc="best")
    ax2.set_xlim(ax1.get_xlim())
    fig.tight_layout()
    os.makedirs(GRAF, exist_ok=True)
    g = os.path.join(GRAF, f"friccion_adaptador_S15_{a.sesion}.png")
    fig.savefig(g, dpi=150)
    plt.close(fig)
    print(f"Gráfica: {g}\nVeredicto: {ver}")


if __name__ == "__main__":
    main()

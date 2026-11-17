"""
Análisis de la calibración de la celda (HX711) con la pesa de 2246 g (S14).

Lee los CSV de registrar_celda.py (sesión cal_20261117) y calcula:
  - el factor nuevo frente a 0.00024704 y 0.001098 N/cuenta;
  - para cada ciclo de la verificación (pesa puesta / quitada): media, std,
    error frente a 22.03 N, repetibilidad entre ciclos y deriva del cero;
  - P-18 reinterpretado con el factor nuevo.
Escribe resumen_calibracion.md aquí y dos gráficas en ../graficos-S14/.

Uso: py analizar_calibracion.py [--sesion cal_20261117]
"""
import argparse
import csv
import os
import statistics as st

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, "..", ".."))
GRAF = os.path.join(RAIZ, "Evidencias", "graficos-S14")

G = 9.80665
MASA_KG = 2.246
F_REF = MASA_KG * G                 # 22.0257 N
K_ANTERIOR = 0.00024704             # guardado en el ESP32 hasta hoy (P-21)
K_S7 = 0.001098                     # P-12
LBF = 4.4482216                     # N por lbf
UMBRAL_N = F_REF / 2                # separa "con pesa" de "sin pesa"
DESCARTE_S = 2.0
DUR_CON_S = 15.0
DUR_SIN_S = 10.0
RUN_MIN_S = 3.0                     # tramos más cortos se consideran manipulación

# Ajustes de P-18 (S11), hechos con force_N grabado con K_ANTERIOR
P18 = [("Ensayo 1 (Trial00530)", 5.15, -26.0), ("Ensayo 2 (Trial00533)", 5.03, -20.0)]

COL_AZUL, COL_NARANJA, COL_GRIS = "#2a78d6", "#eb6834", "#52514e"


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    t = np.array([float(x["t_rel_s"]) for x in r])
    raw = np.array([int(x["raw_code"]) for x in r], dtype=float)
    return t, raw


def leer_log(ruta, clave):
    with open(ruta, encoding="utf-8") as f:
        for l in f:
            if clave in l:
                return float(l.split(":")[-1].split()[0])
    return None


def tramos(t, f):
    """Divide en tramos contiguos por encima / por debajo del umbral."""
    estado = f > UMBRAL_N
    cortes = np.flatnonzero(np.diff(estado.astype(int))) + 1
    ini = np.r_[0, cortes]
    fin = np.r_[cortes, len(t)]
    out = []
    for a, b in zip(ini, fin):
        out.append(dict(con=bool(estado[a]), i0=a, i1=b, t0=t[a], t1=t[b - 1]))
    # une tramos separados por un rebote corto (manipulación de la pesa)
    limpio = []
    for s in out:
        if limpio and (s["t1"] - s["t0"] < RUN_MIN_S or limpio[-1]["con"] == s["con"]):
            if limpio[-1]["con"] == s["con"]:
                limpio[-1]["i1"], limpio[-1]["t1"] = s["i1"], s["t1"]
            continue
        limpio.append(s)
    return limpio


def main():
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sesion", default="cal_20261117")
    a = ap.parse_args()
    p = lambda n: os.path.join(AQUI, f"{a.sesion}_{n}")
    os.makedirs(GRAF, exist_ok=True)

    tara = leer_log(p("a_tara_vacio.log"), "Tara guardada")
    k_esp = leer_log(p("b_k2.246_con_pesa.log"), "Calibracion guardada")
    L = []
    L.append("# Calibración de la celda (HX711) con la pesa de 2246 g — S14\n")
    L.append(f"Masa 2.246 kg → F_ref = {F_REF:.4f} N (g = {G}). Tara del paso a: {tara:.0f} cuentas.\n")

    # --- paso a: vacío -------------------------------------------------------
    t, raw = leer(p("a_tara_vacio.csv"))
    m = np.abs(raw - tara) < 3000          # solo filas después de la tara
    ta, ra = t[m], raw[m]
    pa = np.polyfit(ta, ra, 1)
    L.append("## a. Vacío después de la tara (20 s)\n")
    L.append(f"- {m.sum()} muestras; media {ra.mean() - tara:+.0f} cuentas respecto a la tara; "
             f"std {ra.std():.0f} cuentas = {ra.std() * k_esp:.3f} N; deriva {pa[0] * 60:+.0f} cuentas/min "
             f"({pa[0] * 60 * k_esp:+.3f} N/min); mín/máx {ra.min() - tara:+.0f} / {ra.max() - tara:+.0f} cuentas\n")

    # --- paso b: factor ------------------------------------------------------
    t, raw = leer(p("b_k2.246_con_pesa.csv"))
    rb = raw[t > 2.5]                      # después de que el ESP32 terminó de promediar
    delta_b = rb.mean() - tara
    k_csv = F_REF / delta_b
    L.append("## b. Factor nuevo\n")
    L.append(f"- Factor calculado por el ESP32 (`k2.246`, 20 muestras): **{k_esp:.8f} N/cuenta**")
    L.append(f"- Con los 15 s del CSV: Δ = {delta_b:.0f} cuentas (std {rb.std():.0f}) → {k_csv:.8f} N/cuenta "
             f"({(k_csv / k_esp - 1) * 100:+.2f} % frente al del ESP32)")
    L.append(f"- Cociente nuevo / anterior (0.00024704) = **{k_esp / K_ANTERIOR:.4f}** → el anterior leía "
             f"{(K_ANTERIOR / k_esp - 1) * 100:+.1f} %")
    L.append(f"- Cociente nuevo / S7 (0.001098) = **{k_esp / K_S7:.4f}** → el de la S7 leía "
             f"{K_S7 / k_esp:.2f} veces la fuerza real\n")

    # --- paso c: ciclos -------------------------------------------------------
    t, raw = leer(p("c_ciclos_5x.csv"))
    f = (raw - tara) * k_esp
    with open(p("c_ciclos_5x.csv"), encoding="utf-8") as fh:
        fase = [x.get("fase") for x in csv.DictReader(fh)]
    if all(fase):
        # fases marcadas por el cronómetro de registrar_celda.py (modo ciclos)
        segs = []
        for n in dict.fromkeys(fase):
            if n in ("prep", "fin"):
                continue
            idx = np.flatnonzero(np.array(fase) == n)
            limites = [l for l in open(p("c_ciclos_5x.log"), encoding="utf-8") if l.startswith("# fases")]
            ini = float(limites[0].split(f"{n} ")[1].split("-")[0]) if limites else t[idx[0]]
            fin_ = float(limites[0].split(f"{n} ")[1].split("-")[1].split(";")[0]) if limites else t[idx[-1]]
            segs.append(dict(con=n.startswith("con"), t0=ini, t1=fin_, nombre=n))
    else:
        segs = tramos(t, f)
    for s in segs:
        dur = DUR_CON_S if s["con"] else DUR_SIN_S
        w = (t >= s["t0"] + DESCARTE_S) & (t < s["t0"] + DESCARTE_S + dur) & (t <= s["t1"])
        s["w"] = w
        s["corto"] = (s["t1"] - s["t0"]) < DESCARTE_S + dur - 0.3
        s["media"] = f[w].mean() if w.any() else np.nan
        s["std"] = f[w].std() if w.any() else np.nan
        s["n"] = int(w.sum())
        s["tc"] = t[w].mean() if w.any() else np.nan
    con = [s for s in segs if s["con"]]
    sin = [s for s in segs if not s["con"]]
    L.append("## c. Verificación: 5 ciclos\n")
    L.append(f"Tramos: {len(con)} con pesa, {len(sin)} sin pesa ({'fases del cronómetro' if all(fase) else f'umbral {UMBRAL_N:.1f} N'}). "
             f"Se descartan los primeros {DESCARTE_S:.0f} s de cada tramo y se usan {DUR_CON_S:.0f} s (con) / "
             f"{DUR_SIN_S:.0f} s (sin).\n")
    L.append("| Ciclo | Inicio (s) | n | Media (N) | Std (N) | Error abs. (%) | Cero antes / después (N) | Neta (N) | Error neto (%) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    netas, medias = [], []
    for i, s in enumerate(con, 1):
        idx = segs.index(s)
        antes = segs[idx - 1]["media"] if idx > 0 else np.nan
        desp = segs[idx + 1]["media"] if idx + 1 < len(segs) else np.nan
        cero = np.nanmean([antes, desp])
        neta = s["media"] - cero
        netas.append(neta)
        medias.append(s["media"])
        s["neta"] = neta
        L.append(f"| {i}{' (corto)' if s['corto'] else ''} | {s['t0']:.1f} | {s['n']} | {s['media']:.3f} | "
                 f"{s['std']:.3f} | {(s['media'] / F_REF - 1) * 100:+.2f} | {antes:+.3f} / {desp:+.3f} | "
                 f"{neta:.3f} | {(neta / F_REF - 1) * 100:+.2f} |")
    medias, netas = np.array(medias), np.array(netas)
    ceros = np.array([s["media"] for s in sin])
    tceros = np.array([s["tc"] for s in sin])
    L.append("")
    L.append(f"- Media de los {len(medias)} ciclos: **{medias.mean():.3f} N** "
             f"(error {(medias.mean() / F_REF - 1) * 100:+.2f} %); neta {netas.mean():.3f} N "
             f"({(netas.mean() / F_REF - 1) * 100:+.2f} %)")
    L.append(f"- Repetibilidad entre ciclos: std {medias.std(ddof=1):.3f} N "
             f"({medias.std(ddof=1) / F_REF * 100:.2f} %), rango {np.ptp(medias):.3f} N; "
             f"neta: std {netas.std(ddof=1):.3f} N, rango {np.ptp(netas):.3f} N")
    L.append(f"- Error máximo de un ciclo: {np.max(np.abs(medias / F_REF - 1)) * 100:.2f} % (absoluto), "
             f"{np.max(np.abs(netas / F_REF - 1)) * 100:.2f} % (neto)")
    if len(ceros) > 1:
        pc = np.polyfit(tceros, ceros, 1)
        L.append(f"- Cero en los tramos sin pesa: " + ", ".join(f"{c:+.3f}" for c in ceros) +
                 f" N; deriva {pc[0] * 60:+.3f} N/min; rango {np.ptp(ceros):.3f} N")
    L.append(f"- Ruido dentro de cada tramo: std media {np.mean([s['std'] for s in con]):.3f} N con pesa, "
             f"{np.mean([s['std'] for s in sin]):.3f} N sin pesa\n")

    # --- P-18 reinterpretado --------------------------------------------------
    r = k_esp / K_ANTERIOR
    L.append("## P-18 reinterpretado\n")
    L.append("Los CSV de P-18 se grabaron con **0.00024704 N/cuenta** (comprobado con raw_code y force_N de "
             "`hx711_20261027_144216.csv` y `_144423.csv`), no con el de la S7 como dice el resumen S11. "
             "Los archivos de la AMTI de Trial00530/00533 no están en el repositorio ni en el disco "
             "(solo las gráficas de `pruebas-fuerza-amti-S11/`), así que el ajuste no se puede rehacer. "
             "Como F = (raw − tara)·k, recalcular la fuerza con el factor nuevo multiplica la pendiente y la "
             f"ordenada por el mismo cociente ({r:.4f}).\n")
    L.append("| Ensayo | Pendiente P-18 | Pendiente con factor nuevo | Si Fz en N | Si Fz en lbf (celda/AMTI) |")
    L.append("|---|---|---|---|---|")
    p18_new = []
    for nombre, m_, b_ in P18:
        mn = m_ * r
        p18_new.append(mn)
        L.append(f"| {nombre} | {m_:.2f} | **{mn:.2f}** (ordenada {b_ * r:.0f} N) | {mn:.2f} | **{mn / LBF:.3f}** |")
    L.append("")
    L.append(f"Saturación de la AMTI en P-18: ~115 unidades ≈ 580 N de la celda con el factor anterior → "
             f"{580 * r:.0f} N con el nuevo → {580 * r / 115:.2f} N por unidad, cerca de 1 lbf = {LBF:.3f} N.\n")

    with open(os.path.join(AQUI, "resumen_calibracion.md"), "w", encoding="utf-8") as fo:
        fo.write("\n".join(L) + "\n")
    print("\n".join(L))

    # --- gráfica 1: ciclos -----------------------------------------------------
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": COL_GRIS, "axes.labelcolor": "#0b0b0b"})
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), gridspec_kw={"height_ratios": [2, 1.2]})
    ax1.plot(t, f, color=COL_GRIS, lw=1, label="Fuerza de la celda (factor nuevo)")
    for s in segs:
        if s["w"].any():
            ax1.axvspan(t[s["w"]][0], t[s["w"]][-1], color=COL_AZUL if s["con"] else COL_NARANJA,
                        alpha=0.12, lw=0)
    ax1.axhline(F_REF, color=COL_AZUL, lw=1, ls="--")
    ax1.text(t[-1], F_REF + 0.6, f"Peso de la pesa {F_REF:.2f} N", ha="right", va="bottom", color="#0b0b0b")
    ax1.axhline(0, color=COL_GRIS, lw=0.8)
    ax1.set_xlabel("Tiempo (s)")
    ax1.set_ylabel("Fuerza (N)")
    ax1.set_title("Verificación con la pesa de 2246 g: ventanas usadas (azul, con pesa; naranja, sin pesa)",
                  loc="left", fontsize=10)
    x = np.arange(1, len(medias) + 1)
    ax2.axhspan(-1, 1, color=COL_GRIS, alpha=0.1, lw=0)
    ax2.axhline(0, color=COL_GRIS, lw=0.8)
    ax2.plot(x, (medias / F_REF - 1) * 100, "o-", color=COL_AZUL, lw=2, ms=8, label="Media del tramo con pesa")
    ax2.plot(x, (netas / F_REF - 1) * 100, "s-", color=COL_NARANJA, lw=2, ms=8,
             label="Neta (menos el cero de antes y después)")
    ax2.set_xticks(x)
    ax2.set_xlabel("Ciclo")
    ax2.set_ylabel("Error frente a 22.03 N (%)")
    lim = max(1.5, np.nanmax(np.abs(np.r_[medias / F_REF - 1, netas / F_REF - 1])) * 100 * 1.3)
    ax2.set_ylim(-lim, lim)
    ax2.legend(frameon=False, loc="upper right", ncol=2)
    fig.tight_layout()
    g1 = os.path.join(GRAF, "calibracion_celda_ciclos_S14.png")
    fig.savefig(g1, dpi=150)
    plt.close(fig)

    # --- gráfica 2: P-18 --------------------------------------------------------
    fig, ax = plt.subplots(figsize=(8, 4.4))
    nombres = [n for n, _, _ in P18]
    y = np.arange(len(P18))
    ant = [m_ / LBF for _, m_, _ in P18]
    nue = [m_ / LBF for m_ in p18_new]
    ax.barh(y + 0.2, ant, height=0.36, color=COL_GRIS, label="Factor anterior 0.00024704 N/cuenta")
    ax.barh(y - 0.2, nue, height=0.36, color=COL_AZUL, label=f"Factor nuevo {k_esp:.8f} N/cuenta")
    for yy, v in zip(y + 0.2, ant):
        ax.text(v + 0.01, yy, f"{v:.3f}", va="center")
    for yy, v in zip(y - 0.2, nue):
        ax.text(v + 0.01, yy, f"{v:.3f}", va="center")
    ax.axvline(1, color="#0b0b0b", lw=1, ls="--")
    ax.text(1.0, -0.62, " celda = AMTI", va="bottom")
    ax.set_yticks(y)
    ax.set_yticklabels(nombres)
    ax.set_xlim(0.8, 1.25)
    ax.set_ylim(-0.65, len(P18) - 0.4)
    ax.set_xlabel("Pendiente celda / AMTI, con Fz de la AMTI en lbf (N/N)")
    ax.set_title("P-18 reinterpretado: la pendiente 5.15 era N de la celda por lbf de la AMTI",
                 loc="left", fontsize=10)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=9)
    fig.tight_layout()
    g2 = os.path.join(GRAF, "P18_reinterpretado_S14.png")
    fig.savefig(g2, dpi=150)
    plt.close(fig)
    print(f"\nGráficas: {g1}\n          {g2}")


if __name__ == "__main__":
    main()

"""Gráfica de la prueba de roce incompleta (P-33): intento 1 (adaptador suelto) e intento 2 (ajustado)."""
import csv, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
K, TARA_SIN = 0.00023001, 387371          # tara de la toma sin adaptador (descartada, 17:21)
F_ADAP = 0.409 * 9.80665


def leer(n):
    with open(os.path.join(AQUI, n), encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    return (np.array([float(x["pc_time_unix_s"]) for x in r]),
            (np.array([int(x["raw_code"]) for x in r]) - TARA_SIN) * K)


plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
for ax, archivos, tit in (
        (a1, ["friccion_20261117_intento1_p1_asentamiento_tara.csv", "friccion_20261117_intento1_p2_adaptador.csv"],
         "Intento 1: adaptador apoyado, 3 ciclos levantar / poner"),
        (a2, ["friccion_20261117_p1_asentamiento_tara.csv", "friccion_20261117_chequeo_deriva_ajustado.csv"],
         "Intento 2: adaptador ajustado")):
    t0 = None
    for n in archivos:
        t, f = leer(n)
        t0 = t[0] if t0 is None else t0
        ax.plot(t - t0, f, color="#2a78d6", lw=1)
    ax.axhline(0, color="#52514e", lw=0.8, ls="--")
    ax.axhline(F_ADAP, color="#eb6834", lw=1, ls="--")
    ax.text(ax.get_xlim()[1], F_ADAP + 0.3, f"peso del adaptador {F_ADAP:.2f} N", ha="right", va="bottom", fontsize=9)
    ax.text(ax.get_xlim()[1], 0.3, "celda vacía", ha="right", va="bottom", fontsize=9)
    ax.set_title(tit, loc="left", fontsize=10)
    ax.set_xlabel("Tiempo (s)")
a1.set_ylabel("Fuerza sobre la celda (N, respecto a la celda vacía)")
fig.suptitle("P-33: el adaptador no carga la celda suelto y, ajustado, la precarga y deriva", x=0.01, ha="left", fontsize=11)
fig.tight_layout()
out = os.path.normpath(os.path.join(AQUI, "..", "graficos-S14", "friccion_adaptador_parcial_S14.png"))
fig.savefig(out, dpi=150)
print(out)

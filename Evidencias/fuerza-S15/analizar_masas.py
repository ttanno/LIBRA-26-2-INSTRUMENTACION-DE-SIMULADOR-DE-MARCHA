"""
Verificación de la celda con masas conocidas después de recalibrar (S15).

Lee el CSV de registrar_celda.py (modo ciclos --fases) de la secuencia
    ref0 | P (pylon) | PW (pylon + pesa) | Pd (pylon, bajando) | Z (vacío) | W (pesa) | Z ...
repetida 2 veces. Usa la columna force_N (factor y tara del ESP32, recalibrado
con k2.246 en el mismo montaje). En cada tramo se descartan los primeros 3 s.

Separa:
  - ganancia y linealidad (recta lectura = a · esperado + b con 3 cargas distintas),
  - histéresis (pylon subiendo vs bajando),
  - corrimiento del cero después de cargar (Z frente a ref0).

Uso:
  py analizar_masas.py --sesion fuerza_<fecha> --masa-pylon 1.105 --masa-pesa 2.246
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
DESCARTE = 3.0
TOL_GAN = 0.01        # ±1 % en la ganancia
TOL_CERO = 0.10       # N
TOL_HIST = 0.10       # N, pylon subiendo vs bajando
COL = dict(azul="#2a78d6", nar="#eb6834", aqua="#1baf7a", gris="#52514e")


def cargar(base):
    with open(base + ".csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    tr = np.array([float(x["t_rel_s"]) for x in r])
    fN = np.array([float(x["force_N"]) for x in r])
    lims = {}
    with open(base + ".log", encoding="utf-8") as f:
        for l in f:
            if l.startswith("# fases"):
                for item in l.split(":", 1)[1].split(";"):
                    n, rango = item.split()
                    a, b = rango.split("-")
                    lims[n] = (float(a), float(b))
    return tr, fN, lims


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sesion", required=True)
    ap.add_argument("--nombre", default="m_masas")
    ap.add_argument("--masa-pylon", type=float, default=1.000, help="kg de la MASA B (se mantiene el nombre del argumento)")
    ap.add_argument("--masa-pesa", type=float, default=2.246, help="kg (P-28: 2246 g)")
    a = ap.parse_args()
    base = os.path.join(AQUI, f"{a.sesion}_{a.nombre}")
    tr, fN, lims = cargar(base)
    FP, FW = a.masa_pylon * G, a.masa_pesa * G
    esperado = {"ref0": 0.0, "P": FP, "PW": FP + FW, "Pd": FP, "Z": 0.0, "W": FW}

    filas = []
    for n, (t0, t1) in sorted(lims.items(), key=lambda kv: kv[1][0]):
        tipo = n.rstrip("0123456789") if n != "ref0" else "ref0"
        if tipo not in esperado:
            continue
        m = (tr >= t0 + DESCARTE) & (tr < t1)
        if m.sum() < 5:
            continue
        filas.append(dict(fase=n, tipo=tipo, t0=t0, esp=esperado[tipo], med=fN[m].mean(), std=fN[m].std(ddof=1), n=int(m.sum())))

    # cero de referencia para cada carga: promedio de los ceros (ref0/Z) vecinos
    ceros = [(f["t0"], f["med"]) for f in filas if f["esp"] == 0]
    for f in filas:
        antes = [c for t, c in ceros if t <= f["t0"]]
        despues = [c for t, c in ceros if t > f["t0"]]
        c0 = antes[-1] if antes else despues[0]
        f["neta"] = f["med"] - c0     # contra el último cero antes de la carga

    cargas = [f for f in filas if f["esp"] > 0]
    x = np.array([f["esp"] for f in cargas])
    y = np.array([f["med"] for f in cargas])
    yn = np.array([f["neta"] for f in cargas])
    p = np.polyfit(np.r_[0.0, x], np.r_[filas[0]["med"], y], 1)          # con el cero inicial
    res = np.r_[filas[0]["med"], y] - np.polyval(p, np.r_[0.0, x])
    pn = np.polyfit(x, yn, 1)
    err_rel = (y - x) / x * 100
    # histéresis del pylon: P (subiendo) vs Pd (bajando, después de PW) en cada ciclo
    hist = []
    for f in filas:
        if f["tipo"] == "Pd":
            k = f["fase"][2:]
            up = [g for g in filas if g["fase"] == f"P{k}"]
            if up:
                hist.append(f["med"] - up[0]["med"])
    zs = [f["med"] for f in filas if f["esp"] == 0]
    dz = np.array(zs) - zs[0]

    gan_ok = abs(p[0] - 1) <= TOL_GAN
    cero_ok = np.all(np.abs(dz) <= TOL_CERO)
    hist_ok = all(abs(h) <= TOL_HIST for h in hist) if hist else False

    L = [f"# Celda con masas conocidas — {a.sesion}\n",
         f"Masa B {a.masa_pylon*1000:.0f} g = {FP:.2f} N; pesa {a.masa_pesa*1000:.0f} g = {FW:.2f} N; "
         f"masa B + pesa {FP+FW:.2f} N. Lectura `force_N` del ESP32 (factor y tara guardados). "
         f"Se descartan los primeros {DESCARTE:.0f} s de cada tramo.\n",
         "| Fase | Esperado (N) | Lectura (N) | Std (N) | Error (N) | Error (%) | Neta vs cero previo (N) |",
         "|---|---|---|---|---|---|---|"]
    for f in filas:
        e = f["med"] - f["esp"]
        pct = f"{e / f['esp'] * 100:+.2f}" if f["esp"] > 0 else "—"
        L.append(f"| {f['fase']} | {f['esp']:.2f} | {f['med']:+.3f} | {f['std']:.3f} | {e:+.3f} | {pct} | "
                 f"{f['neta']:+.3f} |")
    L += ["", "## Ganancia y linealidad", "",
          f"- Recta lectura = a · esperado + b (cero inicial + {len(x)} tramos con carga): **a = {p[0]:.4f}**, "
          f"b = {p[1]:+.3f} N, residuo máx {np.abs(res).max():.3f} N",
          f"- Con la lectura neta (restando el cero previo): a = {pn[0]:.4f}, b = {pn[1]:+.3f} N",
          f"- Error relativo por tramo: {err_rel.min():+.2f} a {err_rel.max():+.2f} %",
          f"- Ganancia dentro de ±{TOL_GAN*100:.0f} %: **{'sí' if gan_ok else 'no'}**", "",
          "## Histéresis y cero", "",
          f"- Masa B bajando − subiendo: " + (", ".join(f"{h:+.3f}" for h in hist) + " N" if hist else "sin datos") +
          f" (tolerancia ±{TOL_HIST:.2f} N) → **{'sí' if hist_ok else 'no'}**",
          f"- Cero respecto de ref0 en cada vuelta a vacío: " + ", ".join(f"{d:+.3f}" for d in dz[1:]) +
          f" N (tolerancia ±{TOL_CERO:.2f} N) → **{'sí' if cero_ok else 'no'}**", ""]
    if gan_ok and cero_ok and hist_ok:
        L.append("**Veredicto: la celda queda bien calibrada y sin roce con el adaptador nuevo.** Se puede pasar a los escalones contra la AMTI.")
    else:
        L.append("**Veredicto: revisar** — " + "; ".join(t for t, ok in (("ganancia fuera de ±1 %", gan_ok),
                 ("el cero no vuelve", cero_ok), ("histéresis en la masa B", hist_ok)) if not ok) + ".")
    txt = "\n".join(L) + "\n"
    with open(os.path.join(AQUI, f"resumen_{a.sesion}_masas.md"), "w", encoding="utf-8") as fo:
        fo.write(txt)
    print(txt)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [2, 1]})
    a1.plot(tr, fN, color=COL["azul"], lw=0.8)
    for f in filas:
        t0, t1 = lims[f["fase"]]
        a1.hlines(f["esp"], t0, t1, color=COL["nar"], lw=1.4)
        a1.text((t0 + t1) / 2, f["esp"] + 0.8, f["fase"], ha="center", fontsize=7, color=COL["gris"])
    a1.set_xlabel("t (s)")
    a1.set_ylabel("Fuerza (N)")
    a1.set_title("Lectura de la celda (azul) y carga esperada (naranja)")
    a1.grid(alpha=0.3)
    a2.plot(x, y - x, "o", color=COL["azul"])
    a2.axhline(0, color=COL["gris"], lw=0.8)
    a2.set_xlabel("Esperado (N)")
    a2.set_ylabel("Lectura − esperado (N)")
    a2.set_title(f"a = {p[0]:.4f}")
    a2.grid(alpha=0.3)
    fig.tight_layout()
    os.makedirs(GRAF, exist_ok=True)
    g = os.path.join(GRAF, f"masas_{a.sesion}.png")
    fig.savefig(g, dpi=150)
    print("->", g)


if __name__ == "__main__":
    main()

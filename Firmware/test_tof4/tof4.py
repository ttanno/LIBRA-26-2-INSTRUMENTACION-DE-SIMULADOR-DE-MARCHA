"""
T-ToF4 -- Interferencia entre los dos VL53L1X: registro y análisis.

Firmware: Firmware/test_tof4/test_tof4.ino (comandos '1', '2', 'b').

REGISTRO (interactivo, pide confirmación antes de cada toma):
    py tof4.py --port COM7
    py tof4.py --port COM7 --semilla 1234 --temp 22.5 --nota "panel de MDF"
  9 tomas = 3 por condición (solo ToF1 '1', solo ToF2 '2', ambos 'b') en orden
  aleatorio con semilla guardada; 22 s por toma, se descartan los 2 primeros s
  después del cambio de modo. Guarda en Evidencias/pruebas-tof-S14/:
    tof4_<fecha>_raw.log      todo lo recibido, con hora de la PC (tab) delante
    tof4_<fecha>_tNN_<c>.csv  una toma: t_pc_s, t_rel_s, usada, t_us, modo,
                              dist1_mm, status1, dist2_mm, status2
    tof4_<fecha>_tomas.csv    orden, condición, semilla, inicio, n filas
    tof4_<fecha>_config.txt   semilla, referencia, temperatura, nota, CONFIG/INIT

ANÁLISIS:
    py tof4.py --analizar ../../Evidencias/pruebas-tof-S14/tof4_<fecha>
  Escribe tof4_<fecha>_resumen.md y tof4_<fecha>_graficas.png.
"""
import argparse
import csv
import datetime as dt
import glob
import os
import random
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.normpath(os.path.join(AQUI, "..", "..", "Evidencias", "pruebas-tof-S14"))

# ---- Parámetros de la prueba y del criterio (ajustables) --------------------
DURACION_S = 22.0
DESCARTE_S = 2.0
TOMAS_POR_CONDICION = 3
CONDICIONES = ["1", "2", "b"]
NOMBRE_COND = {"1": "solo ToF1", "2": "solo ToF2", "b": "ambos"}
UMBRAL_DMEDIA_MIN_MM = 2.0     # |Δmedia| < máx(este valor, K_S_ENTRE · s entre tomas)
K_S_ENTRE = 2.0
UMBRAL_RAZON_STD = 1.5         # std(ambos) / std(solo) < este valor
NIVEL_IC = 0.95
BORDE_PANEL_MM = 213.5         # borde de la tabla → panel (regla)
SALIENTE_SOPORTE_MM = 28.6     # soporte rosado más allá del borde de la tabla
SALIENTE_CHIP_MM = 3.4         # placa del ToF más allá de la punta del soporte, incluido el chip
REF_MM = BORDE_PANEL_MM - SALIENTE_SOPORTE_MM - SALIENTE_CHIP_MM   # 181.5: cara del chip → panel
REF_INC_MM = 1.0               # 3 lecturas de regla ±0.5 mm + punto de medida interno del sensor
P23_SESGO_MM = {1: -20.1, 2: -13.8}   # verificación preliminar de distancia (Registro, P-23)


# =============================================================================
# Registro
# =============================================================================
def abrir(port, baud):
    import serial
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, baud, 0.1
    s.dtr = False      # sin reiniciar el ESP32 al abrir
    s.rts = False
    s.open()
    return s


def registrar(a):
    os.makedirs(a.carpeta, exist_ok=True)
    fecha = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(a.carpeta, f"tof4_{fecha}")
    semilla = a.semilla if a.semilla is not None else random.SystemRandom().randrange(1, 10**6)
    orden = [c for c in CONDICIONES for _ in range(TOMAS_POR_CONDICION)]
    random.Random(semilla).shuffle(orden)
    print(f"Semilla {semilla}. Orden: " + " ".join(orden))

    s = abrir(a.port, a.baud)
    raw = open(base + "_raw.log", "w", encoding="utf-8")
    t0 = time.time()
    cabecera = []

    def leer_lineas(hasta, filas=None, t_ini=None):
        pend = b""
        while time.time() < hasta:
            pend += s.read(1024)
            while b"\n" in pend:
                linea, pend = pend.split(b"\n", 1)
                ahora = time.time()
                txt = linea.decode("utf-8", "replace").strip()
                if not txt:
                    continue
                raw.write(f"{ahora - t0:.3f}\t{txt}\n")
                if txt.startswith("#"):
                    cabecera.append(txt)
                    if txt.startswith("# E") or txt.startswith("# INIT") or txt.startswith("# MODO"):
                        print("   [ESP32]", txt)
                    continue
                if filas is not None:
                    p = txt.split(",")
                    if len(p) == 6:
                        tr = ahora - t_ini
                        filas.append([f"{ahora:.3f}", f"{tr:.3f}", int(tr >= DESCARTE_S), *p])

    # cabecera actual del ESP32
    s.reset_input_buffer()
    s.write(b"i\n")
    leer_lineas(time.time() + 1.0)
    tomas = []
    try:
        for k, c in enumerate(orden, 1):
            r = input(f"\nToma {k}/{len(orden)} — {NOMBRE_COND[c]} ('{c}'). Verifica que nada se movió. "
                      f"Enter para empezar, 'q' para salir: ").strip().lower()
            if r == "q":
                print("Registro interrumpido por el usuario.")
                break
            raw.write(f"{time.time() - t0:.3f}\t# PC TOMA {k} COND {c}\n")
            s.reset_input_buffer()
            filas = []
            t_ini = time.time()
            s.write((c + "\n").encode())
            leer_lineas(t_ini + DURACION_S, filas, t_ini)
            nombre = f"{base}_t{k:02d}_{c}.csv"
            with open(nombre, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["t_pc_s", "t_rel_s", "usada", "t_us", "modo", "dist1_mm", "status1", "dist2_mm", "status2"])
                w.writerows(filas)
            n1 = sum(1 for x in filas if x[2] and x[5] != "")
            n2 = sum(1 for x in filas if x[2] and x[7] != "")
            print(f"   {len(filas)} líneas; usadas ToF1 {n1}, ToF2 {n2} -> {os.path.basename(nombre)}")
            tomas.append([k, c, NOMBRE_COND[c], dt.datetime.fromtimestamp(t_ini).isoformat(timespec="seconds"),
                          len(filas), os.path.basename(nombre)])
    finally:
        s.write(b"b\n")
        s.close()
        raw.close()
        with open(base + "_tomas.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["toma", "condicion", "nombre", "inicio", "lineas", "archivo"])
            w.writerows(tomas)
        with open(base + "_config.txt", "w", encoding="utf-8") as f:
            f.write(f"semilla={semilla}\norden={' '.join(orden)}\n"
                    f"borde_tabla_panel_mm={BORDE_PANEL_MM}\nsaliente_soporte_mm={SALIENTE_SOPORTE_MM}\n"
                    f"saliente_placa_chip_mm={SALIENTE_CHIP_MM}\nref_chip_panel_mm={REF_MM:.1f}\n"
                    f"ref_incertidumbre_mm={REF_INC_MM}\ntemperatura_C={a.temp if a.temp is not None else ''}\n"
                    f"nota={a.nota}\nduracion_s={DURACION_S}\ndescarte_s={DESCARTE_S}\n")
            for l in dict.fromkeys(x for x in cabecera if x.startswith(("# CONFIG", "# FORMATO", "# ==="))):
                f.write(l + "\n")
    print(f"\nListo. Para analizar:\n  py tof4.py --analizar \"{base}\"")


# =============================================================================
# Análisis
# =============================================================================
def cargar(base):
    import numpy as np
    tomas = []
    with open(base + "_tomas.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ruta = os.path.join(os.path.dirname(base), r["archivo"])
            d = {1: [], 2: []}
            with open(ruta, encoding="utf-8") as g:
                for x in csv.DictReader(g):
                    if x["usada"] != "1":
                        continue
                    for i in (1, 2):
                        if x[f"dist{i}_mm"] != "":
                            d[i].append((float(x["t_rel_s"]), float(x[f"dist{i}_mm"]), int(x[f"status{i}"])))
            tomas.append(dict(k=int(r["toma"]), c=r["condicion"],
                              d={i: np.array(v).reshape(-1, 3) for i, v in d.items()}))
    cfg = {}
    if os.path.exists(base + "_config.txt"):
        for l in open(base + "_config.txt", encoding="utf-8"):
            if "=" in l and not l.startswith("#"):
                k, v = l.rstrip("\n").split("=", 1)
                cfg[k] = v
            elif l.startswith("#"):
                cfg.setdefault("_cab", []).append(l.strip())
    return tomas, cfg


def stats_toma(arr):
    import numpy as np
    if len(arr) == 0:
        return dict(n=0, nval=0, pct_mal=float("nan"), media=float("nan"), std=float("nan"))
    val = arr[arr[:, 2] == 0, 1]
    return dict(n=len(arr), nval=len(val), pct_mal=100 * (1 - len(val) / len(arr)),
                media=val.mean() if len(val) else float("nan"),
                std=val.std(ddof=1) if len(val) > 1 else float("nan"))


def welch(a, b):
    """Diferencia de medias b − a con IC de Welch (a, b: medias por toma)."""
    import numpy as np
    from scipy import stats
    a, b = np.asarray(a, float), np.asarray(b, float)
    na, nb = len(a), len(b)
    va, vb = a.var(ddof=1), b.var(ddof=1)
    d = b.mean() - a.mean()
    se = np.sqrt(va / na + vb / nb)
    if se == 0:
        return d, d, d, float("inf"), 0.0
    df = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    tc = stats.t.ppf(0.5 + NIVEL_IC / 2, df)
    return d, d - tc * se, d + tc * se, df, se


def analizar(a):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    base = a.analizar[:-4] if a.analizar.endswith(".csv") else a.analizar
    for suf in ("_tomas", "_raw.log", "_resumen.md"):
        if base.endswith(suf):
            base = base[: -len(suf)]
    tomas, cfg = cargar(base)
    nombre = os.path.basename(base)
    L = [f"# T-ToF4 – Interferencia entre los dos VL53L1X ({nombre.replace('tof4_', '')})\n",
         f"Análisis generado el {dt.datetime.now().strftime('%d/%m/%Y %H:%M')}. "
         f"{len(tomas)} tomas de {DURACION_S:.0f} s; se descartan los primeros {DESCARTE_S:.0f} s de cada una.\n",
         "## Configuración e inicio\n"]
    for l in cfg.get("_cab", []):
        L.append(f"- `{l.lstrip('# ').strip()}`")
    L.append(f"- Semilla {cfg.get('semilla', '?')}; orden: {cfg.get('orden', '?')}")
    L.append(f"- Referencia: cara del chip VL53L1X → panel **{REF_MM:.1f} ± {REF_INC_MM:g} mm** "
             f"({BORDE_PANEL_MM} − {SALIENTE_SOPORTE_MM} − {SALIENTE_CHIP_MM}, regla); vale para ToF1 y ToF2 "
             f"(caras de los chips en el mismo plano, verificado con escuadra); "
             f"temperatura {(cfg.get('temperatura_C') + ' °C') if cfg.get('temperatura_C') else 'no anotada'}")
    if cfg.get("nota"):
        L.append(f"- Nota: {cfg['nota']}")
    L.append("")

    res = {}
    filas_toma = []
    for i in (1, 2):
        solo = str(i)
        por_c = {}
        for c in (solo, "b"):
            st = [dict(stats_toma(t["d"][i]), k=t["k"]) for t in tomas if t["c"] == c]
            por_c[c] = st
            for x in st:
                filas_toma.append((i, c, x))
        ms = [x["media"] for x in por_c[solo]]
        mb = [x["media"] for x in por_c["b"]]
        if len(ms) < 2 or len(mb) < 2:
            res[i] = None
            continue
        d, lo, hi, df, se = welch(ms, mb)
        s_entre = np.sqrt((np.var(ms, ddof=1) + np.var(mb, ddof=1)) / 2)
        sd_solo = np.sqrt(np.mean([x["std"] ** 2 for x in por_c[solo]]))
        sd_amb = np.sqrt(np.mean([x["std"] ** 2 for x in por_c["b"]]))
        razon = sd_amb / sd_solo
        umbral = max(UMBRAL_DMEDIA_MIN_MM, K_S_ENTRE * s_entre)
        if razon >= UMBRAL_RAZON_STD or (abs(d) >= umbral and (lo > 0 or hi < 0)):
            ver = "NO PASA"
        elif abs(d) < umbral and razon < UMBRAL_RAZON_STD and lo > -umbral and hi < umbral:
            ver = "PASA"
        else:
            ver = "no concluyente"
        res[i] = dict(ms=ms, mb=mb, d=d, lo=lo, hi=hi, df=df, s_entre=s_entre, sd_solo=sd_solo,
                      sd_amb=sd_amb, razon=razon, umbral=umbral, ver=ver,
                      mal_solo=np.mean([x["pct_mal"] for x in por_c[solo]]),
                      mal_amb=np.mean([x["pct_mal"] for x in por_c["b"]]))

    L.append("## Criterios\n")
    L.append(f"Criterio del plan (S12): sin cambio significativo en media ni en desviación entre «solo» y «ambos». "
             f"Umbrales (ajustables al inicio de `tof4.py`): |Δmedia| < máx({UMBRAL_DMEDIA_MIN_MM:g} mm, "
             f"{K_S_ENTRE:g}·s entre tomas) y razón de desviaciones std(ambos)/std(solo) < {UMBRAL_RAZON_STD:g}. "
             f"**PASA** si se cumplen los dos y el IC {NIVEL_IC * 100:.0f} % de Δmedia queda dentro de ±umbral; "
             f"**NO PASA** si la razón supera el umbral o si |Δmedia| ≥ umbral con el IC sin incluir 0; "
             f"**no concluyente** en otro caso (típicamente, IC demasiado ancho con 3 tomas).\n")
    L.append("| Sensor | Δmedia ambos − solo (mm) | IC 95 % (Welch, medias por toma) | Umbral |Δ| (mm) | Razón de std | Resultado |")
    L.append("|---|---|---|---|---|---|")
    for i in (1, 2):
        r = res[i]
        if r is None:
            L.append(f"| ToF{i} | — | — | — | — | sin datos suficientes |")
            continue
        L.append(f"| ToF{i} | {r['d']:+.2f} | [{r['lo']:+.2f}, {r['hi']:+.2f}] (gl {r['df']:.1f}) | "
                 f"{r['umbral']:.2f} | {r['razon']:.2f} | **{r['ver']}** |")
    L.append("")

    L.append("## Resultados por condición\n")
    L.append("| Sensor | Condición | Media de las medias (mm) | s entre tomas (mm) | std dentro de toma, RMS (mm) | status≠0 medio (%) |")
    L.append("|---|---|---|---|---|---|")
    for i in (1, 2):
        r = res[i]
        if r is None:
            continue
        for c, ms, sd, mal in ((str(i), r["ms"], r["sd_solo"], r["mal_solo"]), ("b", r["mb"], r["sd_amb"], r["mal_amb"])):
            L.append(f"| ToF{i} | {NOMBRE_COND[c]} | {np.mean(ms):.2f} | {np.std(ms, ddof=1):.2f} | {sd:.2f} | {mal:.2f} |")
    L.append("")

    # ---- sesgo absoluto (informativo, no entra en el veredicto) ------------------
    from scipy import stats
    L.append("## Sesgo absoluto (informativo)\n")
    L.append(f"**No entra en el veredicto de T-ToF4**, que es solo la comparación «solo» vs «ambos». Es un insumo "
             f"para T-ToF1. Sesgo = media de las medias por toma − {REF_MM:.1f} mm; IC {NIVEL_IC * 100:.0f} % con t de "
             f"Student sobre las medias por toma (gl = n − 1). La referencia tiene además ±{REF_INC_MM:g} mm propios, "
             f"que no están en el IC. Comparación con P-23 (un punto, montaje y referencia distintos): "
             f"ToF1 {P23_SESGO_MM[1]:+.1f} mm, ToF2 {P23_SESGO_MM[2]:+.1f} mm.\n")
    L.append(f"| Sensor | Condición | n tomas | Media (mm) | Sesgo (mm) | IC {NIVEL_IC * 100:.0f} % (mm) | "
             f"Sesgo dentro de ±{REF_INC_MM:g} mm de la referencia | P-23 (mm) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for i in (1, 2):
        r = res[i]
        if r is None:
            continue
        for c, ms in ((str(i), r["ms"]), ("b", r["mb"])):
            ms = np.asarray(ms, float)
            n = len(ms)
            sesgo = ms.mean() - REF_MM
            hw = stats.t.ppf(0.5 + NIVEL_IC / 2, n - 1) * ms.std(ddof=1) / np.sqrt(n) if n > 1 else float("nan")
            dentro = "sí" if abs(sesgo) <= REF_INC_MM else "no"
            L.append(f"| ToF{i} | {NOMBRE_COND[c]} | {n} | {ms.mean():.2f} | {sesgo:+.2f} | "
                     f"[{sesgo - hw:+.2f}, {sesgo + hw:+.2f}] | {dentro} | {P23_SESGO_MM[i]:+.1f} |")
    L.append("")

    L.append("## Resultados por toma\n")
    L.append("| Toma | Condición | Sensor | Lecturas | Válidas (status 0) | status≠0 (%) | Media (mm) | Std (mm) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for i, c, x in sorted(filas_toma, key=lambda z: (z[2]["k"], z[0])):
        L.append(f"| {x['k']} | {NOMBRE_COND[c]} | ToF{i} | {x['n']} | {x['nval']} | {x['pct_mal']:.2f} | "
                 f"{x['media']:.2f} | {x['std']:.2f} |")
    L.append("")
    L.append("La unidad de la prueba estadística es la media de cada toma (n = 3 por condición), no cada lectura: "
             "las lecturas de una misma toma están autocorrelacionadas y tratarlas como independientes daría un IC "
             "falsamente estrecho. La std dentro de toma solo usa lecturas con status 0.\n")

    # ---- gráficas -----------------------------------------------------------------
    colores = {"1": "#2a78d6", "2": "#1baf7a", "b": "#eb6834"}
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(2, 2, figsize=(12, 7.5), gridspec_kw={"width_ratios": [2.2, 1]})
    for fila, i in enumerate((1, 2)):
        a0, a1 = ax[fila]
        vistos = set()
        for t in tomas:
            arr = t["d"][i]
            if len(arr) == 0:
                continue
            v = arr[arr[:, 2] == 0]
            lab = NOMBRE_COND[t["c"]] if t["c"] not in vistos else None
            vistos.add(t["c"])
            a0.plot(v[:, 0], v[:, 1], color=colores[t["c"]], lw=1, alpha=0.85, label=lab)
        a0.set_title(f"ToF{i}: distancia por toma (status 0)", loc="left", fontsize=10)
        a0.set_xlabel("Tiempo desde el cambio de modo (s)")
        a0.set_ylabel("Distancia (mm)")
        a0.legend(frameon=False, fontsize=9)
        datos, etiquetas, cols = [], [], []
        for c in (str(i), "b"):
            vv = [t["d"][i][t["d"][i][:, 2] == 0, 1] for t in tomas if t["c"] == c and len(t["d"][i])]
            if vv:
                datos.append(np.concatenate(vv))
                etiquetas.append(NOMBRE_COND[c])
                cols.append(colores[c])
        if datos:
            bp = a1.boxplot(datos, patch_artist=True, widths=0.5)
            a1.set_xticks(range(1, len(etiquetas) + 1), etiquetas)
            for p, c in zip(bp["boxes"], cols):
                p.set_facecolor(c)
                p.set_alpha(0.35)
            for m in bp["medians"]:
                m.set_color("#0b0b0b")
        r = res[i]
        a1.set_title(f"ToF{i}: {r['ver'] if r else '—'}", loc="left", fontsize=10)
        a1.set_ylabel("Distancia (mm)")
    fig.tight_layout()
    png = base + "_graficas.png"
    fig.savefig(png, dpi=150)
    plt.close(fig)
    L.append(f"![Distancia por toma y boxplot]({os.path.basename(png)})")

    with open(base + "_resumen.md", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\nResumen: {base}_resumen.md\nGráfica: {png}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", default="COM7")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--semilla", type=int, default=None)
    p.add_argument("--temp", type=float, default=None, help="temperatura ambiente (°C), opcional")
    p.add_argument("--nota", default="")
    p.add_argument("--carpeta", default=CARPETA)
    p.add_argument("--analizar", default=None, help="prefijo tof4_<fecha> (con ruta) a analizar")
    a = p.parse_args()
    if a.analizar:
        analizar(a)
    else:
        registrar(a)


if __name__ == "__main__":
    main()

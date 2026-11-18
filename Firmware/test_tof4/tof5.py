"""
T-ToF5 -- Estabilidad en el tiempo de los dos VL53L1X: registro continuo y análisis.

Firmware: Firmware/test_tof4/test_tof4.ino (arranca en modo 'b', los dos activos;
mismo timing que P-35). No se envían comandos.

REGISTRO (arranque en frío):
    py tof5.py --port COM7 --frio-min 15 --nota "sujeción del ToF2 reapretada"
  Espera a que aparezca el puerto (se puede lanzar con el USB desconectado y
  enchufar después), lo abre reiniciando el ESP32 (RTS) para capturar el
  arranque, y registra 12 min desde la línea "# MODO b" sin descartar nada.
  Guarda en Evidencias/pruebas-tof-S14/:
    tof5_<fecha>_raw.log    todo lo recibido, con hora de la PC (tab) delante
    tof5_<fecha>.csv        t_pc_s, t_s (desde "# MODO b"), t_us, sensor, dist_mm, status
    tof5_<fecha>_config.txt referencia, arranque en frío, nota, CONFIG/INIT

ANÁLISIS:
    py tof5.py --analizar ../../Evidencias/pruebas-tof-S14/tof5_<fecha>
  Escribe tof5_<fecha>_resumen.md y tof5_<fecha>_graficas.png.
"""
import argparse
import csv
import datetime as dt
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.normpath(os.path.join(AQUI, "..", "..", "Evidencias", "pruebas-tof-S14"))

# ---- Parámetros (ajustables) -----------------------------------------------
DURACION_S = 720.0            # 12 min
CALENTAMIENTO_S = 120.0       # 0–2 min: calentamiento; 2–12 min: estabilidad
BLOQUES_S = (60.0, 30.0)      # bloques para la deriva robusta a autocorrelación (el primero decide)
VENTANA_EXTREMOS_S = 60.0     # cambio total = último minuto − primer minuto de la estabilidad
VENTANA_CAL_S = 10.0          # cambio en el calentamiento = media(110–120 s) − media(0–10 s)
NIVEL_IC = 0.95
# Criterio PROVISIONAL (hasta que exista T-ToF1): ruido por lectura de P-35, 1.6–2.0 mm
UMBRAL_CAMBIO_MM = 1.6
UMBRAL_DERIVA_MM_MIN = 0.16
# Referencia (P-35): cara del chip -> panel = 213.5 − 28.6 − 3.4
REF_MM = 181.5
REF_INC_MM = 1.0
P35 = {1: "deriva no significativa; nivel 181.0–182.9 mm entre corridas",
       2: "deriva de hasta −0.6 mm/min; nivel 181.8 → 184.8 → 183.1 mm entre corridas"}


# =============================================================================
# Registro
# =============================================================================
def registrar(a):
    import serial
    import serial.tools.list_ports as lp
    os.makedirs(a.carpeta, exist_ok=True)
    print(f"Esperando el puerto {a.port} (enchufa el USB si está desconectado)...")
    while a.port not in [p.device for p in lp.comports()]:
        time.sleep(0.3)
    time.sleep(0.5)
    fecha = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(a.carpeta, f"tof5_{fecha}")
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = a.port, a.baud, 0.1
    s.dtr = False
    s.rts = False
    s.open()
    s.rts = True                      # reinicio para capturar el arranque completo
    time.sleep(0.1)
    s.rts = False
    t_pc0 = time.time()
    t_modo = None
    cab, filas, errores = [], [], 0
    raw = open(base + "_raw.log", "w", encoding="utf-8")
    raw.write(f"0.000\t# PC INICIO {dt.datetime.now().isoformat(timespec='seconds')} frio_min={a.frio_min}\n")
    pend = b""
    ultimo_aviso = 0
    ultimo_flush = time.time()
    try:
        while True:
            ahora = time.time()
            if t_modo is not None and ahora - t_modo >= DURACION_S:
                break
            if t_modo is None and ahora - t_pc0 > 20:
                print("ERROR: no llegó '# MODO b' en 20 s. ¿Está cargado test_tof4.ino?")
                break
            pend += s.read(2048)
            while b"\n" in pend:
                linea, pend = pend.split(b"\n", 1)
                ahora = time.time()
                txt = linea.decode("utf-8", "replace").strip()
                if not txt:
                    continue
                raw.write(f"{ahora - t_pc0:.3f}\t{txt}\n")
                if txt.startswith("#"):
                    cab.append(txt)
                    if txt.startswith("# MODO") and t_modo is None:
                        t_modo = ahora
                        print("Arrancó el registro:", txt)
                    if txt.startswith(("# E", "# INIT")):
                        print("  [ESP32]", txt)
                        errores += txt.startswith("# E")
                    continue
                p = txt.split(",")
                if t_modo is None or len(p) != 6:
                    continue
                for i, (d, st) in ((1, (p[2], p[3])), (2, (p[4], p[5]))):
                    if d != "":
                        filas.append([f"{ahora:.3f}", f"{ahora - t_modo:.3f}", p[0], i, d, st])
            if time.time() - ultimo_flush > 1.0:      # que el log crezca en disco durante la toma
                raw.flush()
                ultimo_flush = time.time()
            if t_modo is not None and int(ahora - t_modo) // 60 > ultimo_aviso:
                ultimo_aviso = int(ahora - t_modo) // 60
                print(f"  {ultimo_aviso} min de {DURACION_S / 60:.0f}; {len(filas)} lecturas; errores {errores}", flush=True)
    finally:
        s.close()
        raw.close()
        with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t_pc_s", "t_s", "t_us", "sensor", "dist_mm", "status"])
            w.writerows(filas)
        with open(base + "_config.txt", "w", encoding="utf-8") as f:
            f.write(f"inicio={dt.datetime.fromtimestamp(t_pc0).isoformat(timespec='seconds')}\n"
                    f"duracion_s={DURACION_S}\ncalentamiento_s={CALENTAMIENTO_S}\n"
                    f"arranque_frio_min={a.frio_min if a.frio_min is not None else ''}\n"
                    f"ref_chip_panel_mm={REF_MM}\nref_incertidumbre_mm={REF_INC_MM}\n"
                    f"temperatura_C={a.temp if a.temp is not None else ''}\nnota={a.nota}\n")
            for l in dict.fromkeys(x for x in cab if x.startswith(("# CONFIG", "# FORMATO", "# ===", "# INIT", "# MODO"))):
                f.write(l + "\n")
    dur = (time.time() - t_modo) if t_modo else 0
    print(f"\n{'COMPLETO' if dur >= DURACION_S - 1 else 'INCOMPLETO'}: {dur:.0f} s, {len(filas)} lecturas, "
          f"{errores} errores.\nPara analizar:\n  py tof5.py --analizar \"{base}\"")


# =============================================================================
# Análisis
# =============================================================================
def deriva_bloques(t, d, t0, t1, bloque):
    """Pendiente (mm/min) por MCO sobre medias de bloques consecutivos de `bloque` s.
    Promediar por bloques reduce la autocorrelación; el IC usa t con n_bloques − 2 gl."""
    import numpy as np
    from scipy import stats
    bordes = np.arange(t0, t1 + 1e-9, bloque)
    tc, mc = [], []
    for a, b in zip(bordes[:-1], bordes[1:]):
        m = (t >= a) & (t < b)
        if m.sum() > 5:
            tc.append(t[m].mean())
            mc.append(d[m].mean())
    tc, mc = np.array(tc) / 60, np.array(mc)
    n = len(tc)
    X = np.c_[np.ones(n), tc]
    beta, res, *_ = np.linalg.lstsq(X, mc, rcond=None)
    resid = mc - X @ beta
    s2 = resid @ resid / (n - 2)
    se = np.sqrt(s2 / ((tc - tc.mean()) ** 2).sum())
    tcrit = stats.t.ppf(0.5 + NIVEL_IC / 2, n - 2)
    # autocorrelación lag-1 de los residuos de bloque (control)
    r1 = np.corrcoef(resid[:-1], resid[1:])[0, 1] if n > 3 else float("nan")
    return dict(m=beta[1], lo=beta[1] - tcrit * se, hi=beta[1] + tcrit * se, n=n, r1=r1)


def media_ic_bloques(t, d, t0, t1, bloque):
    import numpy as np
    from scipy import stats
    bordes = np.arange(t0, t1 + 1e-9, bloque)
    mc = [d[(t >= a) & (t < b)].mean() for a, b in zip(bordes[:-1], bordes[1:]) if ((t >= a) & (t < b)).sum() > 5]
    mc = np.array(mc)
    hw = stats.t.ppf(0.5 + NIVEL_IC / 2, len(mc) - 1) * mc.std(ddof=1) / np.sqrt(len(mc))
    return mc.mean(), hw


def media_movil(t, d, ventana):
    import numpy as np
    out = np.full(len(d), np.nan)
    j0 = 0
    cs = np.r_[0, np.cumsum(d)]
    j1 = 0
    for k in range(len(d)):        # ventana centrada en t[k]
        while t[j0] < t[k] - ventana / 2:
            j0 += 1
        while j1 < len(d) and t[j1] <= t[k] + ventana / 2:
            j1 += 1
        if t[k] - ventana / 2 >= t[0] and t[k] + ventana / 2 <= t[-1]:
            out[k] = (cs[j1] - cs[j0]) / (j1 - j0)
    return out


def analizar(a):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    base = a.analizar
    for suf in (".csv", "_raw.log", "_resumen.md", "_config.txt"):
        if base.endswith(suf):
            base = base[: -len(suf)]
    nombre = os.path.basename(base)
    cfg, cab = {}, []
    for l in open(base + "_config.txt", encoding="utf-8"):
        if l.startswith("#"):
            cab.append(l.strip())
        elif "=" in l:
            k, v = l.rstrip("\n").split("=", 1)
            cfg[k] = v
    errores = [l.split("\t", 1)[1].strip() for l in open(base + "_raw.log", encoding="utf-8", errors="replace")
               if "\t# E" in l]
    S = {1: [], 2: []}
    corruptas = []   # líneas con bytes basura del puerto serie: se excluyen y se informan
    with open(base + ".csv", encoding="utf-8", errors="replace") as f:
        for x in csv.DictReader(f):
            try:
                S[int(x["sensor"])].append((float(x["t_us"]) / 1e6, float(x["dist_mm"]), int(x["status"])))
            except (TypeError, ValueError, KeyError):
                corruptas.append(x.get("t_s", "?"))
    T0 = min(np.array(v)[:, 0].min() for v in S.values() if v)   # reloj del ESP32, desde la 1.ª lectura

    L = [f"# T-ToF5 – Estabilidad en el tiempo de los dos VL53L1X ({nombre.replace('tof5_', '')})\n",
         f"Análisis generado el {dt.datetime.now().strftime('%d/%m/%Y %H:%M')}. Registro continuo de "
         f"{float(cfg.get('duracion_s', DURACION_S)) / 60:.0f} min en modo `b` (los dos activos), sin descartar el "
         f"inicio: 0–{CALENTAMIENTO_S / 60:.0f} min calentamiento, {CALENTAMIENTO_S / 60:.0f}–"
         f"{DURACION_S / 60:.0f} min estabilidad. Tiempo en el reloj del ESP32 desde la primera lectura.\n",
         "## Configuración e inicio\n"]
    for l in cab:
        L.append(f"- `{l.lstrip('# ').strip()}`")
    frio = cfg.get("arranque_frio_min", "")
    L.append(f"- Inicio {cfg.get('inicio', '?')}; arranque en frío: "
             f"{('galleta desconectada ' + frio + ' min antes') if frio else 'no anotado'}")
    L.append(f"- Referencia: cara del chip → panel **{REF_MM} ± {REF_INC_MM:g} mm** (213.5 − 28.6 − 3.4, regla), "
             f"igual para ToF1 y ToF2; temperatura "
             f"{(cfg.get('temperatura_C') + ' °C') if cfg.get('temperatura_C') else 'no anotada'}")
    if cfg.get("nota"):
        L.append(f"- Nota: {cfg['nota']}")
    L.append("")

    R = {}
    for i in (1, 2):
        arr = np.array(S[i])
        t = arr[:, 0] - T0
        ok = arr[:, 2] == 0
        tv, dv = t[ok], arr[ok, 1]
        est = (tv >= CALENTAMIENTO_S) & (tv < DURACION_S)
        te, de = tv[est], dv[est]
        der = {b: deriva_bloques(te, de, CALENTAMIENTO_S, DURACION_S, b) for b in BLOQUES_S}
        prim = dv[(tv >= CALENTAMIENTO_S) & (tv < CALENTAMIENTO_S + VENTANA_EXTREMOS_S)].mean()
        ult = dv[(tv >= DURACION_S - VENTANA_EXTREMOS_S) & (tv < DURACION_S)].mean()
        c_ini = dv[tv < VENTANA_CAL_S].mean()
        c_fin = dv[(tv >= CALENTAMIENTO_S - VENTANA_CAL_S) & (tv < CALENTAMIENTO_S)].mean()
        der_cal = deriva_bloques(tv, dv, 0, CALENTAMIENTO_S, 10.0)
        media_est, hw_est = media_ic_bloques(te, de, CALENTAMIENTO_S, DURACION_S, BLOQUES_S[0])
        std_min = [(k, dv[(tv >= 60 * k) & (tv < 60 * (k + 1))].std(ddof=1),
                    dv[(tv >= 60 * k) & (tv < 60 * (k + 1))].mean()) for k in range(int(DURACION_S // 60))]
        d0 = der[BLOQUES_S[0]]
        cambio = ult - prim
        no_sig = d0["lo"] <= 0 <= d0["hi"]
        pasa = abs(cambio) < UMBRAL_CAMBIO_MM and (no_sig or abs(d0["m"]) < UMBRAL_DERIVA_MM_MIN)
        R[i] = dict(t=t, d=arr[:, 1], ok=ok, tv=tv, dv=dv, der=der, prim=prim, ult=ult, cambio=cambio,
                    c_ini=c_ini, c_fin=c_fin, der_cal=der_cal, media_est=media_est, hw_est=hw_est,
                    std_min=std_min, n=len(arr), nval=int(ok.sum()), no_sig=no_sig, pasa=pasa,
                    f_hz=(len(arr) - 1) / (t[-1] - t[0]))

    L.append("## Criterio (provisional)\n")
    L.append(f"El plan (S12) pide «deriva menor que la desviación de T-ToF1», pero T-ToF1 aún no está hecha. "
             f"**Provisionalmente** se usa el ruido por lectura de P-35 (1.6–2.0 mm): **PASA** si el cambio total en "
             f"los 10 min de estabilidad es < {UMBRAL_CAMBIO_MM:g} mm **y** la deriva no es significativamente "
             f"distinta de 0 (IC {NIVEL_IC * 100:.0f} % incluye 0) o es < {UMBRAL_DERIVA_MM_MIN:g} mm/min. "
             f"Se revisará cuando exista T-ToF1. La deriva y su IC se calculan sobre medias de bloques de "
             f"{BLOQUES_S[0]:.0f} s (control con {BLOQUES_S[1]:.0f} s), porque las lecturas sueltas están "
             f"autocorrelacionadas y darían un IC falsamente estrecho.\n")
    L.append(f"| Sensor | Deriva {CALENTAMIENTO_S / 60:.0f}–{DURACION_S / 60:.0f} min (mm/min, bloques {BLOQUES_S[0]:.0f} s) | "
             f"IC {NIVEL_IC * 100:.0f} % | Control bloques {BLOQUES_S[1]:.0f} s | Cambio total (mm) | Resultado |")
    L.append("|---|---|---|---|---|---|")
    for i in (1, 2):
        r = R[i]
        d0, d1 = r["der"][BLOQUES_S[0]], r["der"][BLOQUES_S[1]]
        L.append(f"| ToF{i} | {d0['m']:+.3f} | [{d0['lo']:+.3f}, {d0['hi']:+.3f}] | {d1['m']:+.3f} "
                 f"[{d1['lo']:+.3f}, {d1['hi']:+.3f}] | {r['cambio']:+.2f} | **{'PASA' if r['pasa'] else 'NO PASA'}** |")
    L.append("")

    L.append("## Calentamiento y estabilidad\n")
    L.append("| Sensor | Media 0–10 s (mm) | Media 110–120 s (mm) | Cambio en el calentamiento (mm) | Pendiente 0–2 min (mm/min, bloques 10 s) | "
             "Media 1.er min estab. (mm) | Media último min (mm) | Cambio 2–12 min (mm) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for i in (1, 2):
        r = R[i]
        L.append(f"| ToF{i} | {r['c_ini']:.2f} | {r['c_fin']:.2f} | {r['c_fin'] - r['c_ini']:+.2f} | "
                 f"{r['der_cal']['m']:+.2f} [{r['der_cal']['lo']:+.2f}, {r['der_cal']['hi']:+.2f}] | "
                 f"{r['prim']:.2f} | {r['ult']:.2f} | {r['cambio']:+.2f} |")
    L.append("")

    L.append("## Ruido por lectura, minuto a minuto\n")
    L.append("| Minuto | " + " | ".join(f"ToF{i} media (mm) | ToF{i} std (mm)" for i in (1, 2)) + " |")
    L.append("|---|" + "---|" * 4)
    for k in range(int(DURACION_S // 60)):
        L.append(f"| {k}–{k + 1} | " + " | ".join(f"{R[i]['std_min'][k][2]:.2f} | {R[i]['std_min'][k][1]:.2f}"
                                                  for i in (1, 2)) + " |")
    L.append("")

    L.append("## Sesgo absoluto (informativo)\n")
    L.append(f"Media en la ventana de estabilidad − {REF_MM} mm; IC {NIVEL_IC * 100:.0f} % con medias de bloques de "
             f"{BLOQUES_S[0]:.0f} s. La referencia tiene además ±{REF_INC_MM:g} mm. No entra en el criterio.\n")
    L.append("| Sensor | Media 2–12 min (mm) | Sesgo (mm) | IC 95 % (mm) |")
    L.append("|---|---|---|---|")
    for i in (1, 2):
        r = R[i]
        L.append(f"| ToF{i} | {r['media_est']:.2f} | {r['media_est'] - REF_MM:+.2f} | "
                 f"[{r['media_est'] - REF_MM - r['hw_est']:+.2f}, {r['media_est'] - REF_MM + r['hw_est']:+.2f}] |")
    L.append("")

    L.append("## Calidad de los datos\n")
    for i in (1, 2):
        r = R[i]
        L.append(f"- ToF{i}: {r['n']} lecturas ({r['f_hz']:.2f} Hz), status≠0 {100 * (1 - r['nval'] / r['n']):.2f} %")
    L.append(f"- Errores del ESP32 (`# E`): {len(errores)}" + (": " + "; ".join(errores[:5]) if errores else ""))
    L.append(f"- Líneas corruptas en el puerto serie (excluidas del análisis): {len(corruptas)}"
             + (f", en t_pc = {', '.join(corruptas)} s" if corruptas else ""))
    L.append(f"- Autocorrelación lag-1 de los residuos de bloques {BLOQUES_S[0]:.0f} s: ToF1 "
             f"{R[1]['der'][BLOQUES_S[0]]['r1']:+.2f}, ToF2 {R[2]['der'][BLOQUES_S[0]]['r1']:+.2f} "
             f"(con 10 bloques, |r| < ~0.6 no es significativo; si es negativa, el IC de la deriva es conservador, "
             f"más ancho; si fuera positiva y grande, el IC subestimaría la incertidumbre)")
    L.append("")

    L.append("## Comparación con P-35\n")
    for i in (1, 2):
        r = R[i]
        d0 = r["der"][BLOQUES_S[0]]
        L.append(f"- ToF{i}: en P-35, {P35[i]}. Aquí: deriva 2–12 min {d0['m']:+.3f} mm/min "
                 f"[{d0['lo']:+.3f}, {d0['hi']:+.3f}] ({'no significativa' if r['no_sig'] else 'significativa'}); "
                 f"cambio en el calentamiento {r['c_fin'] - r['c_ini']:+.2f} mm; nivel 2–12 min {r['media_est']:.2f} mm.")
    d1, d2 = R[1]["der"][BLOQUES_S[0]], R[2]["der"][BLOQUES_S[0]]
    mas = abs(d2["m"]) > abs(d1["m"]) and not (d1["lo"] <= d2["m"] <= d1["hi"])
    L.append(f"- ¿El ToF2 deriva más que el ToF1? {'Sí' if mas else 'No de forma apreciable'} "
             f"(ToF2 {d2['m']:+.3f} frente a ToF1 {d1['m']:+.3f} mm/min).")
    L.append("")

    # ---- gráfica -----------------------------------------------------------------
    col = {1: "#2a78d6", 2: "#1baf7a"}
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(3, 1, figsize=(12, 10), sharex=True, gridspec_kw={"height_ratios": [2, 2, 1.1]})
    for k, i in enumerate((1, 2)):
        r = R[i]
        x = r["tv"] / 60
        ax[k].plot(x, r["dv"], color="#c3c2b7", lw=0.5, label="lecturas (status 0)")
        ax[k].plot(x, media_movil(r["tv"], r["dv"], 10), color=col[i], lw=1.2, alpha=0.8, label="media móvil 10 s")
        ax[k].plot(x, media_movil(r["tv"], r["dv"], 60), color="#0b0b0b", lw=2, label="media móvil 60 s")
        ax[k].axhline(REF_MM, color="#eb6834", lw=1, ls="--")
        ax[k].axhspan(REF_MM - REF_INC_MM, REF_MM + REF_INC_MM, color="#eb6834", alpha=0.08, lw=0)
        ax[k].text(DURACION_S / 60, REF_MM + REF_INC_MM + 0.15, f"referencia {REF_MM} ± {REF_INC_MM:g} mm", ha="right", va="bottom", fontsize=9)
        ax[k].axvspan(0, CALENTAMIENTO_S / 60, color="#52514e", alpha=0.08, lw=0)
        d0 = r["der"][BLOQUES_S[0]]
        ax[k].set_title(f"ToF{i}: deriva 2–12 min {d0['m']:+.3f} mm/min [{d0['lo']:+.3f}, {d0['hi']:+.3f}], "
                        f"cambio {r['cambio']:+.2f} mm → {'PASA' if r['pasa'] else 'NO PASA'}", loc="left", fontsize=10)
        ax[k].set_ylabel("Distancia (mm)")
        lo, hi = np.percentile(r["dv"], [0.5, 99.5])
        ax[k].set_ylim(min(lo, REF_MM - 2) - 1, max(hi, REF_MM + 2) + 1)
        ax[k].legend(frameon=False, fontsize=8, ncol=3, loc="lower right")
    ax[0].text(CALENTAMIENTO_S / 120, ax[0].get_ylim()[1], "calentamiento", ha="center", va="top", fontsize=9)
    for i in (1, 2):
        sm = R[i]["std_min"]
        ax[2].plot([k + 0.5 for k, _, _ in sm], [s for _, s, _ in sm], "o-", color=col[i], lw=2, ms=6, label=f"ToF{i}")
    ax[2].axvspan(0, CALENTAMIENTO_S / 60, color="#52514e", alpha=0.08, lw=0)
    ax[2].set_ylabel("Std por minuto (mm)")
    ax[2].set_xlabel("Tiempo desde el arranque (min)")
    ax[2].legend(frameon=False, fontsize=9)
    fig.tight_layout()
    png = base + "_graficas.png"
    fig.savefig(png, dpi=150)
    plt.close(fig)
    L.append(f"![Distancia vs tiempo]({os.path.basename(png)})")

    with open(base + "_resumen.md", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\nResumen: {base}_resumen.md\nGráfica: {png}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", default="COM7")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--frio-min", type=float, default=None, help="minutos que la galleta estuvo desconectada")
    p.add_argument("--temp", type=float, default=None)
    p.add_argument("--nota", default="")
    p.add_argument("--carpeta", default=CARPETA)
    p.add_argument("--analizar", default=None)
    a = p.parse_args()
    analizar(a) if a.analizar else registrar(a)


if __name__ == "__main__":
    main()

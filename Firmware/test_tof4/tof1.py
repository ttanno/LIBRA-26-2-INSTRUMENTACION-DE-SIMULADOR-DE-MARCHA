"""
T-ToF1 -- Exactitud estática de los dos VL53L1X en el simulador (montaje final).

Firmware: Firmware/test_tof4/test_tof4.ino en modo 'b' (los dos activos; sin
interferencia según P-35). Mismo timing que P-35/P-37.

Idea: se lleva un eje del simulador a varias posiciones, en orden aleatorio y
con 3 repeticiones por punto. En cada toma se escribe la REFERENCIA medida con
vernier (o la posición comandada si no hay otra) y se registran 20 s de los dos
ToF (se descartan los 2 primeros). El análisis ajusta medido = a·ref + b para el
sensor del eje y da sesgo, ruido, repetibilidad y error tras la corrección.

  ToF1 -> eje X (P-20: 345–453 mm para 100 mm de X)
  ToF2 -> eje Y (P-20: 691–755 mm para 50 mm de Y)

REGISTRO (dejar la galleta encendida >= 4 min antes, P-37):
    py tof1.py --eje X --puntos 0,20,40,60,80,100 --ref relativa ^
               --nota "vernier desde el tope del carro"
  --ref absoluta : la referencia es la distancia cara del chip -> objetivo (mm)
  --resta-mm 60.38 --resta-detalle "32.8+3.4+24.18" : se escribe la lectura de la
                   huincha y el script resta ese valor (usar con --ref absoluta)
  --ref relativa : la referencia es la posición del eje (mm desde un cero fijo);
                   el ajuste da la ganancia y la distancia en el cero del eje,
                   pero no un sesgo absoluto.
  Antes de cada toma el script dice a qué punto llevar el eje y pide la lectura
  de la referencia (Enter = valor nominal). Al final de la toma se puede escribir
  una segunda lectura para comprobar que el eje no se movió ('r' repite la toma).
  Guarda en Evidencias/pruebas-tof-S15/:
    tof1_<fecha>_raw.log, tof1_<fecha>_tNN_<punto>.csv, tof1_<fecha>_tomas.csv,
    tof1_<fecha>_config.txt

  Para seguir una sesión interrumpida:  py tof1.py --seguir ..\\..\\Evidencias\\pruebas-tof-S15\\tof1_<fecha>
  Después de desconectar la galleta:     agrega --encendida-min 0 (espera 4 min mostrando las lecturas)

ANÁLISIS:
    py tof1.py --analizar ../../Evidencias/pruebas-tof-S15/tof1_<fecha>
  Escribe tof1_<fecha>_resumen.md y tof1_<fecha>_graficas.png.
"""
import argparse
import csv
import datetime as dt
import math
import os
import random
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.normpath(os.path.join(AQUI, "..", "..", "Evidencias", "pruebas-tof-S15"))

# ---- Parámetros de la prueba y del criterio (ajustables) --------------------
DURACION_S = 22.0
DESCARTE_S = 2.0
REPS = 3
UMBRAL_RESIDUO_MM = 2.0        # plan S12: error tras la corrección lineal <= ±2 mm
UMBRAL_REPET_MM = 2.0          # std entre repeticiones de un mismo punto (medido − ref)
CALENTAMIENTO_MIN = 4.0        # P-37: el ToF1 se asienta en 2–4 min
SENSOR_EJE = {"X": 1, "Y": 2}
NIVEL_IC = 0.95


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


def leer_config(base):
    cfg = {}
    with open(base + "_config.txt", encoding="utf-8") as f:
        for l in f:
            if "=" in l and not l.startswith("#"):
                k, v = l.rstrip("\n").split("=", 1)
                cfg[k] = v
    return cfg


def leer_tomas(base):
    ruta = base + "_tomas.csv"
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


CAMPOS_TOMAS = ["toma", "punto_nom_mm", "lectura_mm", "lectura2_mm", "ref_mm", "ref2_mm", "inicio", "lineas", "archivo", "valida", "nota"]


def guardar_tomas(base, tomas):
    with open(base + "_tomas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_TOMAS)
        w.writeheader()
        for t in tomas:
            w.writerow({k: t.get(k, "") for k in CAMPOS_TOMAS})


def pedir_float(msg, defecto):
    while True:
        r = input(msg).strip().lower().replace(",", ".")
        if r in ("q", "r", "s"):
            return r
        if r == "":
            return defecto
        try:
            return float(r)
        except ValueError:
            print("   Escribe un número en mm (p. ej. 40.15), Enter para el nominal, 'q' para salir.")


def registrar(a):
    os.makedirs(a.carpeta, exist_ok=True)
    if a.seguir:
        base = a.seguir
        cfg = leer_config(base)
        orden = [float(x) for x in cfg["orden_mm"].split()]
        eje, sensor = cfg["eje"], int(cfg["sensor"])
        a.resta_mm = float(cfg.get("resta_mm") or 0)
        tomas = leer_tomas(base)
        print(f"Siguiendo {os.path.basename(base)}: {sum(1 for t in tomas if t['valida'] == '1')} "
              f"tomas válidas de {len(orden)}.")
    else:
        puntos = [float(x) for x in a.puntos.split(",") if x.strip()]
        eje = a.eje.upper()
        sensor = SENSOR_EJE[eje]
        fecha = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        base = os.path.join(a.carpeta, f"tof1_{fecha}")
        semilla = a.semilla if a.semilla is not None else random.SystemRandom().randrange(1, 10**6)
        orden = [p for p in puntos for _ in range(REPS)]
        random.Random(semilla).shuffle(orden)
        tomas = []
        with open(base + "_config.txt", "w", encoding="utf-8") as f:
            f.write(f"eje={eje}\nsensor={sensor}\nref_tipo={a.ref}\npuntos_mm={' '.join(f'{p:g}' for p in puntos)}\n"
                    f"reps={REPS}\nsemilla={semilla}\norden_mm={' '.join(f'{p:g}' for p in orden)}\n"
                    f"resta_mm={a.resta_mm:g}\nresta_detalle={a.resta_detalle}\n"
                    f"duracion_s={DURACION_S}\ndescarte_s={DESCARTE_S}\n"
                    f"encendida_min={a.encendida_min if a.encendida_min is not None else ''}\n"
                    f"temperatura_C={a.temp if a.temp is not None else ''}\nnota={a.nota}\n")
        print(f"Eje {eje} -> ToF{sensor}. Semilla {semilla}. Orden: " + " ".join(f"{p:g}" for p in orden))


    s = abrir(a.port, a.baud)
    raw = open(base + "_raw.log", "a", encoding="utf-8")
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
                raw.write(f"{ahora:.3f}\t{txt}\n")
                if txt.startswith("#"):
                    cabecera.append(txt)
                    if txt.startswith(("# E", "# INIT", "# MODO")):
                        print("   [ESP32]", txt)
                    continue
                if filas is not None:
                    p = txt.split(",")
                    if len(p) == 6:
                        tr = ahora - t_ini
                        filas.append([f"{ahora:.3f}", f"{tr:.3f}", int(tr >= DESCARTE_S), *p])

    # modo b y cabecera
    s.reset_input_buffer()
    s.write(b"b\n")
    leer_lineas(time.time() + 1.5)
    s.write(b"i\n")
    leer_lineas(time.time() + 1.0)
    # lectura de control
    filas = []
    ti = time.time()
    leer_lineas(ti + 2.0, filas, ti - DESCARTE_S)
    d1 = [float(x[5]) for x in filas if x[5] != ""]
    d2 = [float(x[7]) for x in filas if x[7] != ""]
    if d1 or d2:
        m1 = f"{sum(d1)/len(d1):.1f}" if d1 else "—"
        m2 = f"{sum(d2)/len(d2):.1f}" if d2 else "—"
        print(f"Lectura actual: ToF1 {m1} mm, ToF2 {m2} mm")
    else:
        print("No llegan datos de los ToF: revisa el puerto y que esté cargado test_tof4.ino.")

    # espera de calentamiento (P-37: el ToF1 sube ~1.5 mm en los primeros 2–4 min tras un arranque en frío)
    if a.encendida_min is not None and a.encendida_min < CALENTAMIENTO_MIN:
        falta = (CALENTAMIENTO_MIN - a.encendida_min) * 60
        raw.write(f"{time.time():.3f}\t# PC CALENTAMIENTO encendida_min={a.encendida_min:g} espera_s={falta:.0f}\n")
        with open(base + "_config.txt", "a", encoding="utf-8") as f:
            f.write(f"# calentamiento {dt.datetime.now().isoformat(timespec='seconds')}: "
                    f"encendida {a.encendida_min:g} min, espera {falta:.0f} s\n")
        print(f"Calentamiento: faltan {falta/60:.1f} min (Ctrl+C para cortar). No hace falta no tocar nada.")
        fin = time.time() + falta
        try:
            while time.time() < fin:
                filas = []
                ti = time.time()
                leer_lineas(min(ti + 30, fin), filas, ti - DESCARTE_S)
                d1 = [float(x[5]) for x in filas if x[5] != ""]
                d2 = [float(x[7]) for x in filas if x[7] != ""]
                m1 = f"{sum(d1)/len(d1):.1f}" if d1 else "—"
                m2 = f"{sum(d2)/len(d2):.1f}" if d2 else "—"
                print(f"   faltan {max(0, fin - time.time())/60:.1f} min | ToF1 {m1} mm, ToF2 {m2} mm")
        except KeyboardInterrupt:
            print("   Calentamiento cortado por el usuario (queda anotado en el raw.log).")
            raw.write(f"{time.time():.3f}\t# PC CALENTAMIENTO CORTADO\n")

    try:
        hechas = sum(1 for t in tomas if t["valida"] == "1")
        k_arch = len(tomas)
        while hechas < len(orden):
            p = orden[hechas]
            print(f"\n=== Toma {hechas + 1}/{len(orden)}: lleva el eje {eje} a {p:g} mm y espera a que quede quieto.")
            if a.resta_mm:
                lec = pedir_float(f"   Lectura de la huincha (mm) ['q' salir]: ", None)
                while lec is None:
                    lec = pedir_float("   Escribe la lectura de la huincha (mm): ", None)
                ref = lec - a.resta_mm if isinstance(lec, float) else lec
                if isinstance(ref, float):
                    print(f"   Referencia = {lec:g} − {a.resta_mm:g} = {ref:.2f} mm")
            else:
                lec = ""
                ref = pedir_float(f"   Referencia medida (mm) [Enter = {p:g}, 'q' salir]: ", p)
            if ref == "q":
                print("Registro interrumpido. Para seguir: py tof1.py --seguir \"%s\"" % base)
                break
            if not isinstance(ref, float):
                continue
            input("   No toques el simulador. Enter para registrar 22 s...")
            k_arch += 1
            raw.write(f"{time.time():.3f}\t# PC TOMA {k_arch} PUNTO {p:g} REF {ref:g}\n")
            s.reset_input_buffer()
            filas = []
            t_ini = time.time()
            leer_lineas(t_ini + DURACION_S, filas, t_ini)
            nombre = f"{base}_t{k_arch:02d}_{p:g}.csv"
            with open(nombre, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["t_pc_s", "t_rel_s", "usada", "t_us", "modo", "dist1_mm", "status1", "dist2_mm", "status2"])
                w.writerows(filas)
            u = [x for x in filas if x[2]]
            ds = [float(x[5 if sensor == 1 else 7]) for x in u if x[5 if sensor == 1 else 7] != ""]
            msg = f"{sum(ds)/len(ds):.1f} mm (n={len(ds)})" if ds else "SIN DATOS"
            print(f"   ToF{sensor}: {msg}  -> {os.path.basename(nombre)}")
            if a.resta_mm:
                lec2 = pedir_float("   Lectura de la huincha al terminar (Enter = igual, 'r' repetir toma): ", lec)
                ref2 = lec2 - a.resta_mm if isinstance(lec2, float) else lec2
            else:
                lec2 = ""
                ref2 = pedir_float("   Lectura de la referencia al terminar (Enter = igual, 'r' repetir toma): ", ref)
            valida = "1"
            nota = ""
            if ref2 == "r" or not ds:
                valida, nota = "0", "repetida" if ds else "sin datos"
                ref2 = ""
                print("   Toma marcada como no válida; se repite el mismo punto.")
            elif isinstance(ref2, float) and abs(ref2 - ref) > 0.2:
                print(f"   La referencia cambió {ref2 - ref:+.2f} mm durante la toma; se usa el promedio.")
                nota = f"ref cambió {ref2 - ref:+.2f} mm"
            tomas.append({"toma": k_arch, "punto_nom_mm": f"{p:g}",
                          "lectura_mm": f"{lec:g}" if isinstance(lec, float) else "",
                          "lectura2_mm": f"{lec2:g}" if isinstance(lec2, float) and valida == "1" else "",
                          "ref_mm": f"{ref:g}",
                          "ref2_mm": f"{ref2:g}" if isinstance(ref2, float) else "",
                          "inicio": dt.datetime.fromtimestamp(t_ini).isoformat(timespec="seconds"),
                          "lineas": len(filas), "archivo": os.path.basename(nombre), "valida": valida, "nota": nota})
            guardar_tomas(base, tomas)
            if valida == "1":
                hechas += 1
    finally:
        s.close()
        raw.close()
        guardar_tomas(base, tomas)
        with open(base + "_config.txt", "a", encoding="utf-8") as f:
            for l in dict.fromkeys(x for x in cabecera if x.startswith(("# CONFIG", "# FORMATO", "# ==="))):
                f.write(l + "\n")
    print(f"\nPara analizar:\n  py tof1.py --analizar \"{base}\"")


# =============================================================================
# Análisis
# =============================================================================
def t_crit(gl):
    try:
        from scipy import stats
        return float(stats.t.ppf(0.5 + NIVEL_IC / 2, gl))
    except Exception:
        tabla = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23,
                 12: 2.18, 14: 2.14, 16: 2.12, 18: 2.10, 20: 2.09, 25: 2.06, 30: 2.04}
        ks = [k for k in tabla if k <= gl]
        return tabla[max(ks)] if ks else 12.71


def analizar(a):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    base = a.analizar
    carpeta = os.path.dirname(base)
    cfg = leer_config(base)
    sensor = int(cfg["sensor"])
    otro = 2 if sensor == 1 else 1
    absoluta = cfg.get("ref_tipo", "relativa") == "absoluta"
    tomas = [t for t in leer_tomas(base) if t["valida"] == "1"]
    filas = []
    for t in tomas:
        with open(os.path.join(carpeta, t["archivo"]), encoding="utf-8") as f:
            r = [x for x in csv.DictReader(f) if x["usada"] == "1"]
        res = {}
        for sn in (1, 2):
            v = [(float(x[f"dist{sn}_mm"]), int(x[f"status{sn}"])) for x in r if x[f"dist{sn}_mm"] != ""]
            ok = np.array([d for d, st in v if st == 0])
            res[sn] = dict(n=len(v), n_ok=len(ok), mal=len(v) - len(ok),
                           media=float(ok.mean()) if len(ok) else math.nan,
                           std=float(ok.std(ddof=1)) if len(ok) > 1 else math.nan)
        ref = float(t["ref_mm"])
        if t["ref2_mm"]:
            ref = (ref + float(t["ref2_mm"])) / 2
        filas.append(dict(toma=int(t["toma"]), nom=float(t["punto_nom_mm"]), ref=ref, **{f"s{k}": v for k, v in res.items()}))

    ref = np.array([f["ref"] for f in filas])
    med = np.array([f[f"s{sensor}"]["media"] for f in filas])
    ok = np.isfinite(med)
    ref, med = ref[ok], med[ok]
    filas = [f for f, o in zip(filas, ok) if o]
    n = len(ref)
    A = np.vstack([ref, np.ones(n)]).T
    (pa, pb), *_ = np.linalg.lstsq(A, med, rcond=None)
    res = med - (pa * ref + pb)
    gl = n - 2
    s_res = float(np.sqrt((res ** 2).sum() / gl)) if gl > 0 else math.nan
    sxx = ((ref - ref.mean()) ** 2).sum()
    tc = t_crit(gl) if gl > 0 else math.nan
    se_a = s_res / math.sqrt(sxx) if sxx > 0 else math.nan
    se_b = s_res * math.sqrt(1 / n + ref.mean() ** 2 / sxx) if sxx > 0 else math.nan
    r2 = 1 - (res ** 2).sum() / ((med - med.mean()) ** 2).sum()
    # corrección: real = (medido − b)/a ; error tras corregir en unidades de la referencia
    err_corr = res / pa
    # por punto
    noms = sorted(set(f["nom"] for f in filas))
    por_punto = []
    for p in noms:
        idx = [i for i, f in enumerate(filas) if f["nom"] == p]
        d = med[idx] - ref[idx] if absoluta else (med[idx] - pb) - ref[idx]
        por_punto.append(dict(nom=p, k=len(idx), ref=float(ref[idx].mean()), med=float(med[idx].mean()),
                              sesgo=float(d.mean()), repet=float(d.std(ddof=1)) if len(idx) > 1 else math.nan,
                              ruido=float(np.nanmean([filas[i][f"s{sensor}"]["std"] for i in idx])),
                              res=float(err_corr[idx].mean())))
    repet_max = np.nanmax([q["repet"] for q in por_punto])
    res_max = float(np.abs(err_corr).max())
    pasa_res = res_max <= UMBRAL_RESIDUO_MM
    pasa_rep = repet_max <= UMBRAL_REPET_MM
    # otro sensor (acoplamiento: no debería cambiar al mover este eje)
    mo = np.array([f[f"s{otro}"]["media"] for f in filas])
    mo_ok = mo[np.isfinite(mo)]
    po = np.polyfit(ref[np.isfinite(mo)], mo_ok, 1) if len(mo_ok) > 2 else [math.nan, math.nan]
    mal_tot = sum(f[f"s{sensor}"]["mal"] for f in filas)
    n_tot = sum(f[f"s{sensor}"]["n"] for f in filas)

    nombre = os.path.basename(base)
    lin = [f"# T-ToF1 — exactitud estática del ToF{sensor} (eje {cfg['eje']}) — {nombre}", "",
           f"- Referencia: **{'absoluta (cara del chip → objetivo)' if absoluta else 'relativa (posición del eje)'}**. "
           f"Puntos {cfg['puntos_mm']} mm × {cfg['reps']} en orden aleatorio (semilla {cfg['semilla']}); "
           f"{DURACION_S:g} s por toma, se descartan {DESCARTE_S:g} s; solo lecturas con status 0.",
           (f"- Referencia = lectura de la huincha − {cfg['resta_mm']} mm ({cfg.get('resta_detalle', '')}).\n"
            if float(cfg.get("resta_mm") or 0) else "") +
           f"- Galleta encendida antes de empezar: {cfg.get('encendida_min') or 'no anotado'} min. "
           f"Temperatura: {cfg.get('temperatura_C') or 'no anotada'}. Nota: {cfg.get('nota', '')}",
           f"- Tomas válidas: {n}. Lecturas con status ≠ 0 del ToF{sensor}: {mal_tot} de {n_tot}.", "",
           "## Recta medido = a · ref + b (sobre las medias por toma)", "",
           f"- **a = {pa:.4f} ± {tc*se_a:.4f}** (IC {NIVEL_IC:.0%}); "
           f"b = {pb:.2f} ± {tc*se_b:.2f} mm; R² = {r2:.5f}; std residual {s_res:.2f} mm",
           ]
    if absoluta:
        lin.append(f"- Ganancia: el ToF{sensor} mide {100*(pa-1):+.2f} % de la distancia; "
                   f"el sesgo por punto va de {min(q['sesgo'] for q in por_punto):+.2f} a {max(q['sesgo'] for q in por_punto):+.2f} mm.")
    else:
        lin.append(f"- Ganancia frente al desplazamiento del eje: {100*(pa-1):+.2f} %. "
                   f"b = distancia que lee el ToF{sensor} en el cero del eje (no es un sesgo: la referencia es relativa).")
    lin += [f"- Corrección: real = (medido − {pb:.2f}) / {pa:.4f}", "",
            "## Por punto", "",
            "| Punto (mm) | Tomas | Ref. media (mm) | ToF media (mm) | " + ("ToF − ref (mm)" if absoluta else "Desplaz. ToF − ref (mm)") +
            " | Repetibilidad (mm) | Ruido por lectura (mm) | Error tras corregir (mm) |",
            "|---|---|---|---|---|---|---|---|"]
    for q in por_punto:
        lin.append(f"| {q['nom']:g} | {q['k']} | {q['ref']:.2f} | {q['med']:.2f} | {q['sesgo']:+.2f} | "
                   f"{q['repet']:.2f} | {q['ruido']:.2f} | {q['res']:+.2f} |")
    lin += ["", "## Criterio", "",
            f"- Error máximo de una toma tras la corrección lineal: **{res_max:.2f} mm** (criterio ≤ {UMBRAL_RESIDUO_MM:g} mm) → "
            f"**{'PASA' if pasa_res else 'NO PASA'}**",
            f"- Repetibilidad máxima entre tomas de un punto: **{repet_max:.2f} mm** (criterio ≤ {UMBRAL_REPET_MM:g} mm) → "
            f"**{'PASA' if pasa_rep else 'NO PASA'}**",
            f"- Para fijar el criterio definitivo de T-ToF5: std residual de la recta {s_res:.2f} mm; repetibilidad máx {repet_max:.2f} mm.",
            "", f"## ToF{otro} mientras se movía el eje {cfg['eje']}", "",
            f"- Rango de sus medias: {np.nanmin(mo):.1f}–{np.nanmax(mo):.1f} mm "
            f"(pendiente {po[0]:+.4f} mm/mm). Si no es ~0, el eje {cfg['eje']} también cambia la distancia del ToF{otro} "
            f"(geometría o acoplamiento mecánico).", ""]
    with open(base + "_resumen.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lin))

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    ax[0].plot(ref, med, "o", color="#2a78d6", ms=5, label="tomas")
    xx = np.linspace(ref.min(), ref.max(), 50)
    ax[0].plot(xx, pa * xx + pb, "-", color="#52514e", lw=1, label=f"a={pa:.4f}, b={pb:.1f} mm")
    if absoluta:
        ax[0].plot(xx, xx, "--", color="#eb6834", lw=1, label="ideal")
    ax[0].set_xlabel("Referencia (mm)")
    ax[0].set_ylabel(f"ToF{sensor} (mm)")
    ax[0].set_title(f"ToF{sensor} frente a la referencia (eje {cfg['eje']})")
    ax[0].legend(frameon=False, fontsize=8)
    ax[0].grid(alpha=0.3)
    ax[1].axhspan(-UMBRAL_RESIDUO_MM, UMBRAL_RESIDUO_MM, color="#1baf7a", alpha=0.12, label=f"±{UMBRAL_RESIDUO_MM:g} mm")
    ax[1].plot(ref, err_corr, "o", color="#2a78d6", ms=5)
    ax[1].axhline(0, color="#52514e", lw=0.8)
    ax[1].set_xlabel("Referencia (mm)")
    ax[1].set_ylabel("Error tras corregir (mm)")
    ax[1].set_title("Residuos de la recta")
    ax[1].legend(frameon=False, fontsize=8)
    ax[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(base + "_graficas.png", dpi=150)
    print("\n".join(lin))
    print(f"\n-> {nombre}_resumen.md y {nombre}_graficas.png")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", default="COM7")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--eje", choices=["X", "Y", "x", "y"], default="X")
    p.add_argument("--puntos", default="0,20,40,60,80,100", help="posiciones nominales del eje (mm), separadas por coma")
    p.add_argument("--ref", choices=["absoluta", "relativa"], default="relativa")
    p.add_argument("--resta-mm", type=float, default=0.0,
                   help="mm a restar a la lectura de la huincha para obtener la referencia (cara del chip -> objetivo)")
    p.add_argument("--resta-detalle", default="", help="de dónde sale la resta, p. ej. '32.8+3.4+24.18'")
    p.add_argument("--encendida-min", type=float, default=None, help="minutos que lleva encendida la galleta")
    p.add_argument("--semilla", type=int, default=None)
    p.add_argument("--temp", type=float, default=None)
    p.add_argument("--nota", default="")
    p.add_argument("--carpeta", default=CARPETA)
    p.add_argument("--seguir", default=None, help="prefijo tof1_<fecha> (con ruta) de una sesión a continuar")
    p.add_argument("--analizar", default=None, help="prefijo tof1_<fecha> (con ruta) a analizar")
    a = p.parse_args()
    if a.analizar:
        analizar(a)
    else:
        registrar(a)


if __name__ == "__main__":
    main()

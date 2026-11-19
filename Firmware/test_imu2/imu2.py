"""
T-IMU2 -- Exactitud angular del BNO055 (roll) contra una referencia: alturas con vernier (--L) o inclinometro.
Plan: Reportes-Semanales/S12/Resumen-Semana12.md (tabla 2.2).

Firmware: Firmware/test_wifi_ap_bno055 (C-35/C-38): linea por Serial con
Calib[...], Euler[...] (EMA), EulerCrudo[...] y RollCorr (correccion S9).

Registro (no reinicia el ESP32):
  py imu2.py --port COM7 --incl "modelo, resolucion, exactitud" --temp 22 --nota "..."
  12 tomas (0/10/20/30 deg x 3) en orden aleatorio con semilla. En cada toma:
  llevar la plataforma al angulo aproximado, escribir la lectura del
  inclinometro, el script espera ASENTAMIENTO_S y graba GRABACION_S; al final
  se vuelve a pedir el inclinometro (Enter = igual). Foto/video sugerido con
  el nombre que muestra el script.

Analisis:
  py imu2.py --analizar ../../Evidencias/pruebas-imu-S14/imu2_<fecha>
"""
import argparse, csv, datetime as dt, math, os, random, re, statistics as stt, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

ANGULOS = (0, 10, 20, 30)
REPETICIONES = 3
ASENTAMIENTO_S = 5.0
GRABACION_S = 30.0
MAX_RANGO_DEG = 0.5          # si el roll se mueve mas que esto en la toma, se avisa
S9_A, S9_B = 0.9697, -0.514  # recta S9 usada por el firmware: medido = a*real + b
CRITERIO_RES_DEG = 0.5
CARPETA = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "..", "..", "Evidencias", "pruebas-imu-S14"))

RE = {
    "calib": re.compile(r"Calib\[sys,gyro,accel,mag\]=(\d+),(\d+),(\d+),(\d+)"),
    "ema": re.compile(r"\| Euler\[heading,roll,pitch\]=([-\d.]+),([-\d.]+),([-\d.]+)"),
    "crudo": re.compile(r"EulerCrudo\[heading,roll,pitch\]=([-\d.]+),([-\d.]+),([-\d.]+)"),
    "corr": re.compile(r"RollCorr=([-\d.]+)"),
}
CAMPOS = ["t_pc_s", "toma", "ang_nom", "sys", "gyr", "acc", "mag",
          "head_ema", "roll_ema", "pitch_ema", "head_crudo", "roll_crudo", "pitch_crudo", "roll_corr"]


def parsear(l):
    m = {k: r.search(l) for k, r in RE.items()}
    if not all(m.values()):
        return None
    return ([int(x) for x in m["calib"].groups()] + [float(x) for x in m["ema"].groups()]
            + [float(x) for x in m["crudo"].groups()] + [float(m["corr"].group(1))])


def pedir_float(msg, defecto=None):
    while True:
        s = input(msg).strip().replace(",", ".")
        if s.lower() == "q":
            raise KeyboardInterrupt
        if s == "" and defecto is not None:
            return defecto
        try:
            return float(s)
        except ValueError:
            print("  Escribe un número (p. ej. 10.3) o q para salir.")


def pedir_alturas(msg, L, defecto=None, a=0.0):
    """Pide h1 y h2 (mm) en una linea y devuelve (h1, h2, angulo de la placa en grados).
    h1 en la punta de la pestana (largo a, perpendicular a la placa), h2 en la placa a L del vertice:
    angulo = atan(a / L) + asin((h2 - h1) / sqrt(L^2 + a^2)). Con a = 0, asin((h2 - h1) / L)."""
    while True:
        s = input(msg).strip().replace(",", " ").split()
        if s and s[0].lower() == "q":
            raise KeyboardInterrupt
        if not s and defecto is not None:
            return defecto
        try:
            h1, h2 = float(s[0]), float(s[1])
            D = math.hypot(L, a)
            r = (h2 - h1) / D
            if abs(r) > 1:
                raise ValueError
            ang = math.degrees(math.atan2(a, L) + math.asin(r))
            print(f"    h2 − h1 = {h2 - h1:.2f} mm → {ang:.3f}°")
            return h1, h2, ang
        except (ValueError, IndexError):
            print("  Escribe las dos alturas en mm separadas por espacio (p. ej. 22.40 48.75), o q para salir.")


def registrar(a):
    import serial
    os.makedirs(a.carpeta, exist_ok=True)
    nombre = "imu2_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(a.carpeta, nombre)
    semilla = a.semilla if a.semilla is not None else int(dt.datetime.now().strftime("%Y%m%d"))
    orden = [x for x in ANGULOS for _ in range(REPETICIONES)]
    random.Random(semilla).shuffle(orden)
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True, cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
    except Exception:
        commit = "?"

    s = serial.Serial()
    s.port, s.baudrate, s.timeout = a.port, 115200, 0.3
    s.dtr = s.rts = False            # no reiniciar el ESP32
    s.open()
    raw = open(base + "_raw.log", "w", encoding="utf-8")
    fcsv = open(base + ".csv", "w", newline="", encoding="utf-8")
    w = csv.writer(fcsv); w.writerow(CAMPOS)
    ftomas = open(base + "_tomas.csv", "w", newline="", encoding="utf-8")
    wt = csv.writer(ftomas)
    wt.writerow(["toma", "ang_nom", "incl_antes", "incl_despues", "t_ini", "t_fin", "n", "rango_roll", "calib_fin", "nota",
                 "h1_antes", "h2_antes", "h1_despues", "h2_despues"])
    t0 = time.time()

    def leer_hasta(t_fin, toma=None, ang=None):
        filas = []
        while time.time() < t_fin:
            l = s.readline().decode(errors="replace").strip()
            if not l:
                continue
            tp = time.time() - t0
            raw.write(f"{tp:.3f}\t{l}\n")
            v = parsear(l)
            if v is not None and toma is not None:
                filas.append([round(tp, 3), toma, ang] + v)
        return filas

    with open(base + "_config.txt", "w", encoding="utf-8") as f:
        f.write(f"inicio={dt.datetime.now().isoformat(timespec='seconds')}\nsemilla={semilla}\n"
                f"orden={','.join(map(str, orden))}\ninclinometro={a.incl}\nreferencia={('vernier, angulo = atan(a / L) + asin((h2 - h1) / sqrt(L^2 + a^2)), L = ' + str(a.L) + ' mm, a = ' + str(a.a) + ' mm') if a.L else 'inclinometro'}\ntemperatura_C={a.temp or ''}\n"
                f"nota={a.nota}\ncommit={commit}\nfirmware=Firmware/test_wifi_ap_bno055 (C-35/C-38)\n"
                f"asentamiento_s={ASENTAMIENTO_S}\ngrabacion_s={GRABACION_S}\n")

    print(f"T-IMU2: {len(orden)} tomas, orden (semilla {semilla}): {orden}")
    print(f"Archivos: {base}_*\n")
    # comprobar que llegan datos
    s.reset_input_buffer()
    prueba = leer_hasta(time.time() + 2, 0, -1)
    if not prueba:
        print("No llegan líneas Euler/RollCorr. ¿Está cargado test_wifi_ap_bno055 y cerrado el visor?")
        return
    c = prueba[-1]
    print(f"Ahora: roll {c[8]:.2f}°, pitch {c[9]:.2f}°, Calib sys,gyr,acc,mag = {c[3]},{c[4]},{c[5]},{c[6]}\n")

    k = 0
    try:
        while k < len(orden):
            ang = orden[k]
            toma = k + 1
            print(f"=== Toma {toma}/{len(orden)}: lleva la plataforma a ~{ang}° "
                  f"(foto/video: imu2_toma{toma:02d}_{ang}deg) ===")
            hs = ["", "", "", ""]
            if a.L:
                h1, h2, incl1 = pedir_alturas("  Cuando esté quieta, mide con el vernier y escribe h1 h2 (mm) [q = salir]: ", a.L, None, a.a)
                hs[0:2] = [h1, h2]
            else:
                incl1 = pedir_float("  Cuando esté quieta, escribe la lectura del inclinómetro (°) y Enter [q = salir]: ")
            s.reset_input_buffer()
            print(f"  Asentando {ASENTAMIENTO_S:.0f} s... no toques nada")
            leer_hasta(time.time() + ASENTAMIENTO_S)
            print(f"  Grabando {GRABACION_S:.0f} s (toma la foto ahora, sin tocar la plataforma)...")
            filas = []
            t_ini = time.time() - t0
            fin = time.time() + GRABACION_S
            while time.time() < fin:
                filas += leer_hasta(min(fin, time.time() + 5), toma, ang)
                print(f"    {max(0, fin - time.time()):4.0f} s restantes", flush=True)
            t_fin = time.time() - t0
            raw.flush()
            if not filas:
                print("  Sin datos en la toma; se repite.")
                continue
            rolls = [x[8] for x in filas]
            rango = max(rolls) - min(rolls)
            if a.L:
                h1b, h2b, incl2 = pedir_alturas("  Al terminar, vuelve a medir h1 h2 (Enter = sin cambio): ",
                                                a.L, (hs[0], hs[1], incl1), a.a)
                hs[2:4] = [h1b, h2b]
            else:
                incl2 = pedir_float(f"  Inclinómetro al terminar (Enter = {incl1:g}): ", incl1)
            nota = ""
            if rango > MAX_RANGO_DEG or abs(incl2 - incl1) > 0.15:
                print(f"  AVISO: rango del roll {rango:.2f}° / referencia {incl1:.2f}° → {incl2:.2f}°.")
                if input("  ¿Repetir la toma? (s/n): ").strip().lower().startswith("s"):
                    wt.writerow([toma, ang, incl1, incl2, f"{t_ini:.1f}", f"{t_fin:.1f}", len(filas),
                                 f"{rango:.3f}", "", "DESCARTADA (repetida)"] + hs)
                    ftomas.flush()
                    continue
                nota = "movimiento"
            for x in filas:
                w.writerow(x)
            fcsv.flush()
            cal = filas[-1][3:7]
            wt.writerow([toma, ang, incl1, incl2, f"{t_ini:.1f}", f"{t_fin:.1f}", len(filas),
                         f"{rango:.3f}", ",".join(map(str, cal)), nota] + hs)
            ftomas.flush()
            print(f"  OK: roll medio {stt.mean(rolls):.2f}° ({len(filas)} lecturas), "
                  f"Calib {','.join(map(str, cal))}\n")
            k += 1
    except KeyboardInterrupt:
        print("\nInterrumpido; se guarda lo grabado.")
    finally:
        for f in (raw, fcsv, ftomas):
            f.close()
        s.close()
    print(f"\n{k} tomas completas. Para analizar:\n  py imu2.py --analizar \"{base}\"")


def ols(x, y):
    import numpy as np
    from scipy import stats
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    A = np.vstack([x, np.ones(n)]).T
    (a, b), *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - (a * x + b)
    s2 = (res @ res) / (n - 2)
    cov = s2 * np.linalg.inv(A.T @ A)
    t = stats.t.ppf(0.975, n - 2)
    return a, b, t * cov[0, 0] ** 0.5, t * cov[1, 1] ** 0.5, res, s2 ** 0.5


def comparar_inclinometro(tomas, I, R, signo):
    """Si hay lecturas del inclinometro digital junto al vernier: recta del IMU contra el
    inclinometro y diferencia vernier - inclinometro."""
    import numpy as np
    idx = [j for j, t in enumerate(tomas) if t.get("dig") is not None]
    if len(idx) < 3:
        return [], []
    D = signo * np.array([tomas[j]["dig"] for j in idx])
    a2, b2, ea2, eb2, res2, _ = ols(D, R[idx])
    dif = I[idx] - D
    ad, bd, ead, ebd, _, _ = ols(D, I[idx])
    return [f"| Roll EMA vs. inclinómetro digital ({len(idx)} tomas) | {a2:.4f} ± {ea2:.4f} | {b2:+.3f} ± {eb2:.3f} | – | "
            f"{np.max(np.abs(res2)):.3f} |"], [
            f"- Referencia (vernier) − inclinómetro: media {dif.mean():+.3f}°, std {dif.std(ddof=1):.3f}°; "
            f"recta vernier = {ad:.4f} (± {ead:.4f}) · inclinómetro {bd:+.3f} (± {ebd:.3f})°. "
            "Si la pendiente incluye 1, las dos referencias concuerdan en escala."]


def analizar(base):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    nombre = os.path.basename(base)
    cfg = {}
    for l in open(base + "_config.txt", encoding="utf-8"):
        if "=" in l:
            k, v = l.rstrip("\n").split("=", 1); cfg[k] = v
    datos = {}
    with open(base + ".csv", encoding="utf-8") as f:
        for x in csv.DictReader(f):
            datos.setdefault(int(x["toma"]), []).append(x)
    tomas = []
    with open(base + "_tomas.csv", encoding="utf-8") as f:
        for x in csv.DictReader(f):
            if x["nota"].startswith("DESCARTADA"):
                continue
            t = int(x["toma"]); d = datos[t]
            col = lambda c: np.array([float(r[c]) for r in d])
            tomas.append(dict(toma=t, nom=int(x["ang_nom"]),
                              incl=(float(x["incl_antes"]) + float(x["incl_despues"])) / 2,
                              dincl=float(x["incl_despues"]) - float(x["incl_antes"]),
                              roll=col("roll_ema").mean(), roll_c=col("roll_crudo").mean(),
                              std=col("roll_crudo").std(ddof=1), pitch=np.mod(col("pitch_crudo"), 360.0).mean(),
                              corr=col("roll_corr").mean(), n=len(d), cal=x["calib_fin"], nota=x["nota"],
                              dig=float(x["incl_dig"]) if x.get("incl_dig") and x.get("ref_principal") == "vernier"
                              else None))   # solo se compara si hubo vernier además del inclinómetro
    I = np.array([t["incl"] for t in tomas]); R = np.array([t["roll"] for t in tomas])
    signo = 1
    if np.corrcoef(I, R)[0, 1] < 0:
        signo = -1; I = -I        # inclinometro con el sentido opuesto al roll
    a, b, ea, eb, res, sres = ols(I, R)
    Rc = np.array([t["roll_c"] for t in tomas]); ac, bc, eac, ebc, resc, _ = ols(I, Rc)
    P = np.mod(np.array([t["pitch"] for t in tomas]), 360.0)
    ap, bp, eap, _, _, _ = ols(I, P)
    C = np.array([t["corr"] for t in tomas]); errC = C - I
    errS = R - I
    pasa_res = np.max(np.abs(res)) < CRITERIO_RES_DEG
    fila_dig, nota_dig = comparar_inclinometro(tomas, I, R, signo)

    L = [f"# T-IMU2 – Exactitud angular del BNO055 ({nombre.replace('imu2_', '')})\n",
         f"Análisis generado el {dt.datetime.now().strftime('%d/%m/%Y %H:%M')}. Roll del BNO055 "
         f"(`Euler`, EMA, sin corregir) frente a la referencia; media de cada toma de {GRABACION_S:.0f} s.\n",
         "## Configuración\n"]
    for k in ("inicio", "referencia", "inclinometro", "temperatura_C", "nota", "commit", "firmware", "semilla", "orden"):
        L.append(f"- {k}: {cfg.get(k, '') or 'no anotado'}")
    if signo < 0:
        L.append("- La referencia marca con el sentido opuesto al roll: se usa −lectura.")
    L += ["\n## Tomas\n",
          "| Toma | Nominal (°) | Referencia (°) | Δ ref. antes→después | Roll EMA (°) | Roll crudo (°) | std crudo (°) | Pitch (°) | Roll − ref. (°) | RollCorr − ref. (°) | Calib | Nota |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for t, i, e, ec in zip(tomas, I, errS, errC):
        L.append(f"| {t['toma']} | {t['nom']} | {i:.2f} | {t['dincl']:+.2f} | {t['roll']:.2f} | {t['roll_c']:.2f} | "
                 f"{t['std']:.3f} | {t['pitch']:.2f} | {e:+.2f} | {ec:+.2f} | {t['cal']} | {t['nota']} |")
    L += ["\n## Recta medido = a · referencia + b (OLS sobre las medias por toma, IC 95 % con t, n − 2 gl)\n",
          "| Señal | a | b (°) | Error residual std (°) | Máx. |residuo| (°) |", "|---|---|---|---|---|",
          f"| Roll EMA | {a:.4f} ± {ea:.4f} | {b:+.3f} ± {eb:.3f} | {sres:.3f} | {np.max(np.abs(res)):.3f} |",
          f"| Roll crudo | {ac:.4f} ± {eac:.4f} | {bc:+.3f} ± {ebc:.3f} | – | {np.max(np.abs(resc)):.3f} |", *fila_dig,
          f"\n- Recta de la S9 (firmware): a = {S9_A}, b = {S9_B}°. "
          f"a de la S9 {'dentro' if abs(S9_A - a) <= ea else 'fuera'} del IC de a; "
          f"b de la S9 {'dentro' if abs(S9_B - b) <= eb else 'fuera'} del IC de b.",
          *nota_dig,
          f"- **Error residual** (no linealidad + repetibilidad): máx. {np.max(np.abs(res)):.2f}° → "
          f"**{'PASA' if pasa_res else 'NO PASA'}** (< {CRITERIO_RES_DEG}°).",
          f"- Error sin corregir (roll − referencia): media {errS.mean():+.2f}°, máx. |{np.max(np.abs(errS)):.2f}|°.",
          f"- Error con la corrección de la S9 (`RollCorr` − referencia): media {errC.mean():+.2f}°, "
          f"máx. |{np.max(np.abs(errC)):.2f}|° (anticipa T-IMU3; esta misma sesión no es independiente)."
          + (" **No aplica en esta sesión:** el roll crece con signo opuesto al de la S9 y `RollCorr` "
             "asume el sentido original." if signo < 0 else ""),
          f"- Pitch frente al ángulo: pendiente {ap:+.4f} ± {eap:.4f} °/°. "
          + ("No cambia de forma significativa: el eje de giro está alineado con el roll del sensor."
             if abs(ap) <= eap else
             f"Cambia con el ángulo ({ap * 30:+.2f}° en 30°): el eje de giro está desalineado unos "
             f"{np.degrees(np.arcsin(min(abs(ap), 1))):.1f}° respecto del eje de roll del sensor. Eso reduce la "
             f"ganancia del roll en un factor cos = {np.cos(np.arcsin(min(abs(ap), 1))):.4f} "
             f"({(1 - np.cos(np.arcsin(min(abs(ap), 1)))) * 100:.2f} %).")
          + (" Pitch tomado de `EulerCrudo` (el `Euler` EMA del firmware no reenvuelve el pitch a ±180°)."),
          "\n## Por ángulo nominal\n",
          "| Nominal (°) | n | Referencia media (°) | Roll − ref. medio (°) | Rango entre repeticiones (°) | RollCorr − ref. medio (°) |",
          "|---|---|---|---|---|---|"]
    for ang in ANGULOS:
        idx = [j for j, t in enumerate(tomas) if t["nom"] == ang]
        if idx:
            L.append(f"| {ang} | {len(idx)} | {I[idx].mean():.2f} | {errS[idx].mean():+.2f} | "
                     f"{np.ptp(errS[idx]):.2f} | {errC[idx].mean():+.2f} |")

    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
    xs = np.linspace(min(I.min(), 0) - 2, I.max() + 2, 50)
    ax[0].plot(xs, xs, "--", color="#999", lw=1, label="ideal")
    ax[0].plot(xs, S9_A * xs + S9_B, ":", color="#c0392b", lw=1.5, label=f"S9: {S9_A}·x {S9_B:+}")
    ax[0].plot(xs, a * xs + b, color="#2a6fdb", lw=2, label=f"ajuste: {a:.4f}·x {b:+.3f}")
    ax[0].plot(I, R, "o", color="#2a6fdb", ms=7, mec="white")
    ax[0].set(xlabel="Referencia (°)", ylabel="Roll BNO055 (°)", title="Roll medido vs. referencia")
    ax[0].legend(frameon=False, fontsize=9)
    ax[1].axhspan(-CRITERIO_RES_DEG, CRITERIO_RES_DEG, color="#eee")
    ax[1].axhline(0, color="#999", lw=1)
    ax[1].plot(I, errS, "o", color="#7f8c8d", label="roll − ref. (sin corregir)")
    if signo > 0:   # con el sentido invertido RollCorr (S9) no aplica
        ax[1].plot(I, errC, "s", color="#1aa37a", label="RollCorr − ref. (S9)")
    ax[1].plot(I, res, "^", color="#2a6fdb", label="residuo del ajuste")
    ax[1].set(xlabel="Referencia (°)", ylabel="Error (°)", title=f"Errores (banda ±{CRITERIO_RES_DEG}°)")
    ax[1].legend(frameon=False, fontsize=9)
    ax[2].plot(I, P, "o", color="#8e44ad")
    ax[2].plot(xs, ap * xs + bp, color="#8e44ad", lw=1)
    ax[2].set(xlabel="Referencia (°)", ylabel="Pitch (°)", title=f"Pitch (pendiente {ap:+.4f} °/°)")
    for x in ax:
        x.spines[["top", "right"]].set_visible(False); x.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(base + "_graficas.png", dpi=130)
    L.append(f"\n![Gráficas]({nombre}_graficas.png)")
    open(base + "_resumen.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


def angulo_alturas(h1, h2, L, a=0.0):
    return math.degrees(math.atan2(a, L) + math.asin((h2 - h1) / math.hypot(L, a)))


def parsear_pares(txt):
    """'h1 h2; h1 h2; ...' -> [(h1, h2), ...]"""
    pares = []
    for trozo in txt.split(";"):
        v = trozo.replace(",", " ").split()
        if v:
            pares.append((float(v[0]), float(v[1])))
    return pares


TOMAS_CAMPOS = ["toma", "ang_nom", "incl_antes", "incl_despues", "t_ini", "t_fin", "n", "rango_roll", "calib_fin",
                "nota", "h1_antes", "h2_antes", "h1_despues", "h2_despues", "pares_antes", "pares_despues", "std_ref_antes",
                "incl_dig", "incl_dig_lecturas", "ref_principal"]


def leer_cfg(base):
    cfg = {}
    for l in open(base + "_config.txt", encoding="utf-8"):
        if "=" in l:
            k, v = l.rstrip("\n").split("=", 1); cfg[k] = v
    return cfg


def resumen_pares(pares, L, a):
    angs = [angulo_alturas(h1, h2, L, a) for h1, h2 in pares]
    h1 = stt.mean(p[0] for p in pares); h2 = stt.mean(p[1] for p in pares)
    sd = stt.stdev(angs) if len(angs) > 1 else float("nan")
    return h1, h2, stt.mean(angs), sd, angs


def toma_unica(a):
    """Modo por pasos: cada llamada graba una toma con las alturas dadas (--alturas).
    La sesion (orden, L, a) vive en <base>_config.txt; --sesion nueva la crea."""
    import serial
    if a.sesion == "nueva":
        if not a.L:
            sys.exit("Para una sesión nueva hace falta --L (y --a si h1 va en la pestaña).")
        os.makedirs(a.carpeta, exist_ok=True)
        base = os.path.join(a.carpeta, "imu2_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S"))
        semilla = a.semilla if a.semilla is not None else int(dt.datetime.now().strftime("%Y%m%d"))
        orden = [x for x in ANGULOS for _ in range(REPETICIONES)]
        random.Random(semilla).shuffle(orden)
        try:
            commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                    cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
        except Exception:
            commit = "?"
        with open(base + "_config.txt", "w", encoding="utf-8") as f:
            f.write(f"inicio={dt.datetime.now().isoformat(timespec='seconds')}\nsemilla={semilla}\n"
                    f"orden={','.join(map(str, orden))}\ninclinometro={a.incl}\n"
                    f"referencia=vernier, angulo = atan(a / L) + asin((h2 - h1) / sqrt(L^2 + a^2)), "
                    f"L = {a.L} mm, a = {a.a} mm\nL_mm={a.L}\na_mm={a.a}\ntemperatura_C={a.temp or ''}\n"
                    f"nota={a.nota}\ncommit={commit}\nfirmware=Firmware/test_wifi_ap_bno055 (C-35/C-38)\n"
                    f"asentamiento_s={ASENTAMIENTO_S}\ngrabacion_s={GRABACION_S}\nmodo=toma por toma\n")
        with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(CAMPOS)
        with open(base + "_tomas.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(TOMAS_CAMPOS)
        print(f"Sesión creada: {base}\nOrden (semilla {semilla}): {orden}\nToma 1: {orden[0]}°")
        return
    base = a.sesion
    cfg = leer_cfg(base)
    L, aa = float(cfg["L_mm"]), float(cfg["a_mm"])
    orden = [int(x) for x in cfg["orden"].split(",")]
    with open(base + "_tomas.csv", encoding="utf-8") as f:
        filas_t = list(csv.DictReader(f))
    validas = [r for r in filas_t if not r["nota"].startswith("DESCARTADA")]

    if a.despues:                      # alturas al terminar, para la ultima toma valida
        r = validas[-1]
        pares = parsear_pares(a.despues)
        h1, h2, ang, sd, angs = resumen_pares(pares, L, aa)
        r.update(h1_despues=f"{h1:.3f}", h2_despues=f"{h2:.3f}", incl_despues=f"{ang:.4f}",
                 pares_despues=a.despues)
        d = ang - float(r["incl_antes"])
        with open(base + "_tomas.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, TOMAS_CAMPOS); w.writeheader(); w.writerows(filas_t)
        print(f"Toma {r['toma']}: después {ang:.3f}° (antes {float(r['incl_antes']):.3f}°, Δ {d:+.3f}°)"
              + ("  AVISO: cambió más de 0.15°" if abs(d) > 0.15 else ""))
        return
    if a.descartar:
        for r in filas_t:
            if r["toma"] == str(a.descartar) and not r["nota"].startswith("DESCARTADA"):
                r["nota"] = "DESCARTADA " + (a.nota or "")
        with open(base + "_tomas.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, TOMAS_CAMPOS); w.writeheader(); w.writerows(filas_t)
        print(f"Toma {a.descartar} descartada; se repite ese ángulo.")
        return

    k = len(validas)
    if k >= len(orden):
        sys.exit("Ya están las 12 tomas. Analiza con --analizar.")
    toma = max([int(r["toma"]) for r in filas_t] + [0]) + 1
    ang_nom = orden[k]
    lect = [float(x.replace(",", ".")) for x in (a.inclinometro or "").split(";") if x.strip()]
    incl_dig = stt.mean(lect) if lect else None
    if a.alturas:
        pares = parsear_pares(a.alturas)
        h1, h2, ang, sd, angs = resumen_pares(pares, L, aa)
        ref_principal = "vernier"
        print(f"Toma {toma} (n.º {k + 1}/12), nominal {ang_nom}°: vernier {ang:.3f}° "
              f"({len(pares)} pares: {', '.join(f'{x:.3f}' for x in angs)}"
              + (f"; std {sd:.3f}°" if len(pares) > 1 else "") + ")", flush=True)
    elif lect:
        pares, h1, h2, ang = [], float("nan"), float("nan"), incl_dig
        sd = stt.stdev(lect) if len(lect) > 1 else float("nan")
        ref_principal = "inclinometro"
        print(f"Toma {toma} (n.º {k + 1}/12), nominal {ang_nom}°: solo inclinómetro", flush=True)
    else:
        sys.exit("Hace falta --alturas y/o --inclinometro.")
    if lect:
        print(f"  Inclinómetro: {incl_dig:.3f}° ({'; '.join(f'{x:g}' for x in lect)})"
              + (f"; vernier − inclinómetro = {ang - incl_dig:+.3f}°" if a.alturas else ""), flush=True)

    s = serial.Serial()
    s.port, s.baudrate, s.timeout = a.port, 115200, 0.3
    s.dtr = s.rts = False
    s.open()
    raw = open(base + "_raw.log", "a", encoding="utf-8")
    t_ref = time.time()
    filas = []
    try:
        s.reset_input_buffer()
        fin_asent = time.time() + ASENTAMIENTO_S
        fin = fin_asent + GRABACION_S
        while time.time() < fin:
            l = s.readline().decode(errors="replace").strip()
            if not l:
                continue
            raw.write(f"{time.time():.3f}\ttoma{toma}\t{l}\n")
            v = parsear(l)
            if v is not None and time.time() >= fin_asent:
                filas.append([round(time.time(), 3), toma, ang_nom] + v)
    finally:
        raw.close(); s.close()
    if not filas:
        sys.exit("Sin datos del IMU: ¿firmware test_wifi_ap_bno055 cargado y visor cerrado?")
    rolls = [x[8] for x in filas]
    rango = max(rolls) - min(rolls)
    cal = filas[-1][3:7]
    with open(base + ".csv", "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(filas)
    nota = "movimiento" if rango > MAX_RANGO_DEG else ""
    with open(base + "_tomas.csv", "a", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, TOMAS_CAMPOS).writerow(dict(
            toma=toma, ang_nom=ang_nom, incl_antes=f"{ang:.4f}", incl_despues=f"{ang:.4f}",
            t_ini=f"{t_ref + ASENTAMIENTO_S:.1f}", t_fin=f"{time.time():.1f}", n=len(filas), rango_roll=f"{rango:.3f}",
            calib_fin=",".join(map(str, cal)), nota=nota, h1_antes=f"{h1:.3f}", h2_antes=f"{h2:.3f}",
            pares_antes=a.alturas or "", std_ref_antes="" if math.isnan(sd) else f"{sd:.4f}",
            incl_dig="" if incl_dig is None else f"{incl_dig:.4f}", incl_dig_lecturas=a.inclinometro or "",
            ref_principal=ref_principal))
    rm = stt.mean(rolls)
    print(f"  Grabada: {len(filas)} lecturas, roll {rm:.2f}° (rango {rango:.2f}°), Calib {','.join(map(str, cal))}"
          f"\n  roll − referencia = {rm - ang:+.2f}°, RollCorr − referencia = {stt.mean(x[13] for x in filas) - ang:+.2f}°"
          + ("\n  AVISO: el roll se movió más de 0.5° durante la toma" if nota else ""))
    print(f"Siguiente: " + (f"toma {k + 2}/12 → {orden[k + 1]}°" if k + 1 < len(orden) else "fin, analizar"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sesion", default=None, help="modo toma por toma: 'nueva' o la base imu2_<fecha>")
    p.add_argument("--alturas", default=None, help="'h1 h2; h1 h2; ...' (mm) para grabar la siguiente toma")
    p.add_argument("--inclinometro", default=None, help="'x; y; z' lecturas del inclinómetro digital (°)")
    p.add_argument("--despues", default=None, help="'h1 h2; ...' medidas al terminar la última toma")
    p.add_argument("--descartar", type=int, default=None, help="número de toma a descartar")
    p.add_argument("--port", default="COM7")
    p.add_argument("--incl", default="", help="instrumento de referencia (modelo, resolución)")
    p.add_argument("--L", type=float, default=None,
                   help="vertice -> punto de h2 sobre la placa (mm): referencia por alturas con vernier")
    p.add_argument("--a", type=float, default=0.0,
                   help="vertice -> punto de h1 en la pestana perpendicular (mm); 0 si h1 esta sobre la placa")
    p.add_argument("--temp", type=float, default=None)
    p.add_argument("--nota", default="")
    p.add_argument("--semilla", type=int, default=None)
    p.add_argument("--carpeta", default=CARPETA)
    p.add_argument("--analizar", default=None)
    a = p.parse_args()
    if a.analizar:
        analizar(a.analizar)
    elif a.sesion:
        toma_unica(a)
    else:
        registrar(a)

"""
Registro de la celda de carga (HX711) para la calibración con masa patrón (S14).

Firmware: Firmware/test_hx711/test_hx711.ino (salida "raw_code,force_N,tared,calibrated").

Subcomandos:
  config   Reinicia el ESP32 y guarda el encabezado de arranque (tara y factor
           guardados en flash). No envía comandos.
  tramo    Abre el puerto SIN reiniciar, envía opcionalmente un comando
           ("t", "k2.246", ...) y registra N segundos.

Cada tramo genera:
  <carpeta>/<sesion>_<nombre>.csv : pc_time_iso, pc_time_unix_s, t_rel_s,
                                    raw_code, force_N, tared, calibrated
  <carpeta>/<sesion>_<nombre>.log : todo lo que llegó por el Serial que no
                                    es una fila de datos (respuestas a comandos)

Ejemplos:
  py registrar_celda.py config --port COM7
  py registrar_celda.py tramo --port COM7 --nombre a_vacio --duracion 20 --cmd t
  py registrar_celda.py tramo --port COM7 --nombre b_k --duracion 15 --cmd k2.246
  py registrar_celda.py ciclos --port COM7 --nombre c_ciclos_5x   (ventana con cronómetro)
"""
import argparse
import csv
import datetime as dt
import os
import statistics
import sys
import time

import serial

CARPETA = os.path.dirname(os.path.abspath(__file__))


def abrir(port, baud, reiniciar):
    s = serial.Serial()
    s.port = port
    s.baudrate = baud
    s.timeout = 0.2
    # Con DTR y RTS en falso antes de abrir, el CP210x no reinicia el ESP32.
    s.dtr = False
    s.rts = False
    s.open()
    if reiniciar:
        s.rts = True
        time.sleep(0.1)
        s.rts = False
    return s


def es_dato(linea):
    p = linea.split(",")
    if len(p) != 4:
        return None
    try:
        return int(p[0]), float(p[1]), int(p[2]), int(p[3])
    except ValueError:
        return None


def cmd_config(a):
    s = abrir(a.port, a.baud, reiniciar=True)
    t0 = time.time()
    lineas = []
    buf = b""
    while time.time() - t0 < a.duracion:
        buf += s.read(4096)
    s.close()
    lineas = buf.decode("utf-8", "replace").splitlines()
    sesion = a.sesion or dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta = os.path.join(a.carpeta, f"{sesion}_config_arranque.log")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f"# PC {dt.datetime.now().isoformat(timespec='milliseconds')} reinicio y lectura {a.duracion} s\n")
        f.write("\n".join(lineas) + "\n")
    for l in lineas:
        if es_dato(l) is None:
            print(l)
    datos = [d for d in map(es_dato, lineas) if d]
    if datos:
        crudos = [d[0] for d in datos]
        print(f"\n{len(datos)} filas de datos; raw medio = {statistics.mean(crudos):.0f}; "
              f"force_N medio = {statistics.mean(d[1] for d in datos):.4f}")
    print(f"Guardado: {ruta}")


def cmd_tramo(a):
    sesion = a.sesion or dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(a.carpeta, f"{sesion}_{a.nombre}")
    s = abrir(a.port, a.baud, reiniciar=False)
    time.sleep(0.3)
    s.reset_input_buffer()
    otros = []
    filas = []
    t0 = time.time()
    if a.cmd:
        s.write((a.cmd + "\n").encode())
        otros.append(f"{dt.datetime.now().isoformat(timespec='milliseconds')} >> {a.cmd}")
    pend = b""
    while time.time() - t0 < a.duracion:
        pend += s.read(512)
        while b"\n" in pend:
            linea, pend = pend.split(b"\n", 1)
            ahora = time.time()
            txt = linea.decode("utf-8", "replace").strip()
            if not txt:
                continue
            d = es_dato(txt)
            if d is None:
                otros.append(f"{dt.datetime.fromtimestamp(ahora).isoformat(timespec='milliseconds')} {txt}")
                print("  [ESP32]", txt)
                continue
            filas.append([dt.datetime.fromtimestamp(ahora).isoformat(timespec="milliseconds"),
                          f"{ahora:.3f}", f"{ahora - t0:.3f}", *d])
    s.close()
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pc_time_iso", "pc_time_unix_s", "t_rel_s", "raw_code", "force_N", "tared", "calibrated"])
        w.writerows(filas)
    with open(base + ".log", "w", encoding="utf-8") as f:
        f.write("\n".join(otros) + "\n")
    if filas:
        crudos = [r[3] for r in filas]
        fz = [r[4] for r in filas]
        dur = float(filas[-1][2]) - float(filas[0][2])
        print(f"{len(filas)} filas en {dur:.1f} s ({(len(filas) - 1) / dur if dur else 0:.2f} Hz)")
        print(f"raw: media {statistics.mean(crudos):.0f}, std {statistics.pstdev(crudos):.0f}, "
              f"min {min(crudos)}, max {max(crudos)}")
        print(f"force_N: media {statistics.mean(fz):.4f}, std {statistics.pstdev(fz):.4f}")
    else:
        print("SIN DATOS")
    print(f"Guardado: {base}.csv / .log")


def cmd_ciclos(a):
    """Ciclos de quitar/poner la pesa guiados por una ventana con cronómetro y pitidos.
    Cada fila del CSV lleva la fase vigente (prep, sin1, con1, ..., sinN+1)."""
    import threading
    import tkinter as tk
    try:
        import winsound
        pitar = lambda f, d: threading.Thread(target=winsound.Beep, args=(f, d), daemon=True).start()
    except ImportError:
        pitar = lambda f, d: None

    comandos = {}
    if a.fases:
        # --fases "etiqueta|texto|segundos[|comando]; ..."  (en el texto, "/" = salto de línea)
        fases = []
        for item in a.fases.split(";"):
            partes = [x.strip() for x in item.split("|")]
            if len(partes) < 3:
                continue
            fases.append((partes[0], partes[1].replace("/", "\n"), float(partes[2])))
            if len(partes) > 3 and partes[3]:
                comandos[partes[0]] = partes[3]
    else:
        fases = [("prep", "PESA PUESTA\nno toques nada", a.prep)]
        for i in range(1, a.ciclos + 1):
            fases.append((f"sin{i}", f"QUITA LA PESA\nciclo {i} de {a.ciclos}", a.sin))
            fases.append((f"con{i}", f"PON LA PESA (centrada)\nciclo {i} de {a.ciclos}", a.con))
        fases.append((f"sin{a.ciclos + 1}", "QUITA LA PESA\ny déjala fuera", a.sin + 3))
    total = sum(d for _, _, d in fases)
    limites, acc = [], 0.0
    for nombre, _, d in fases:
        limites.append((acc, acc + d, nombre))
        acc += d

    sesion = a.sesion or dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(a.carpeta, f"{sesion}_{a.nombre}")
    s = abrir(a.port, a.baud, reiniciar=False)
    time.sleep(0.3)
    s.reset_input_buffer()
    filas, otros = [], []
    estado = {"fin": False, "t0": time.time()}

    def fase_en(tr):
        for i0, i1, n in limites:
            if i0 <= tr < i1:
                return n
        return "fin"

    def lector():
        pend = b""
        while not estado["fin"]:
            pend += s.read(512)
            while b"\n" in pend:
                linea, pend = pend.split(b"\n", 1)
                ahora = time.time()
                txt = linea.decode("utf-8", "replace").strip()
                if not txt:
                    continue
                d = es_dato(txt)
                tr = ahora - estado["t0"]
                if d is None:
                    otros.append(f"{dt.datetime.fromtimestamp(ahora).isoformat(timespec='milliseconds')} {txt}")
                    continue
                filas.append([dt.datetime.fromtimestamp(ahora).isoformat(timespec="milliseconds"),
                              f"{ahora:.3f}", f"{tr:.3f}", *d, fase_en(tr)])

    raiz = tk.Tk()
    raiz.title("Calibración celda — ciclos")
    raiz.attributes("-topmost", True)
    raiz.geometry("760x460")
    lbl = tk.Label(raiz, font=("Segoe UI", 34, "bold"), justify="center")
    lbl.pack(expand=True, fill="both")
    cnt = tk.Label(raiz, font=("Segoe UI", 90, "bold"))
    cnt.pack(expand=True, fill="both")
    pie = tk.Label(raiz, font=("Segoe UI", 12))
    pie.pack(fill="x")
    previo = {"fase": None, "seg": None}

    def tic():
        tr = time.time() - estado["t0"]
        if tr >= total:
            estado["fin"] = True
            lbl.config(text="TERMINADO\npuedes soltar todo", bg="#d9ead3")
            cnt.config(text="OK", bg="#d9ead3")
            pitar(1000, 600)
            raiz.after(2500, raiz.destroy)
            return
        for (i0, i1, n), (_, txt, _) in zip(limites, fases):
            if i0 <= tr < i1:
                break
        resta = int(-(-(i1 - tr) // 1))
        color = "#fde2cf" if n.startswith("sin") else ("#d5e5f8" if n.startswith("con") else "#eeeeee")
        if n != previo["fase"]:
            pitar(1400 if n.startswith("con") else 900, 400)
            previo["fase"] = n
            if n in comandos:
                s.write((comandos[n] + "\n").encode())
                otros.append(f"{dt.datetime.now().isoformat(timespec='milliseconds')} >> {comandos[n]} (inicio de {n})")
        elif resta != previo["seg"] and resta <= 3:
            pitar(700, 120)
        previo["seg"] = resta
        lbl.config(text=txt, bg=color)
        cnt.config(text=str(resta), bg=color)
        pie.config(text=f"Grabando… {tr:5.0f} / {total:.0f} s · {len(filas)} muestras", bg=color)
        raiz.after(100, tic)

    threading.Thread(target=lector, daemon=True).start()
    raiz.after(0, tic)
    raiz.mainloop()
    estado["fin"] = True
    time.sleep(0.3)
    s.close()
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pc_time_iso", "pc_time_unix_s", "t_rel_s", "raw_code", "force_N", "tared", "calibrated", "fase"])
        w.writerows(filas)
    with open(base + ".log", "w", encoding="utf-8") as f:
        f.write("# fases (s): " + "; ".join(f"{n} {i0:.0f}-{i1:.0f}" for i0, i1, n in limites) + "\n")
        f.write("\n".join(otros) + "\n")
    completo = time.time() - estado["t0"] >= total - 0.5
    print(f"{len(filas)} filas; {'COMPLETO' if completo else 'INTERRUMPIDO (ventana cerrada antes de tiempo)'}")
    print(f"Guardado: {base}.csv / .log")


def main():
    sys.stdout.reconfigure(errors="replace")  # basura del arranque del ESP32 en consolas cp1252
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modo", choices=["config", "tramo", "ciclos"])
    p.add_argument("--ciclos", type=int, default=5)
    p.add_argument("--con", type=float, default=17.0, help="s con pesa por ciclo (se descartan 2)")
    p.add_argument("--sin", type=float, default=12.0, help="s sin pesa por ciclo (se descartan 2)")
    p.add_argument("--prep", type=float, default=8.0, help="s iniciales con la pesa puesta")
    p.add_argument("--fases", default="",
                   help='secuencia propia "etiq|texto|s[|cmd]; ..." (reemplaza --ciclos/--con/--sin/--prep)')
    p.add_argument("--port", default="COM7")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--duracion", type=float, default=5.0)
    p.add_argument("--nombre", default="tramo")
    p.add_argument("--cmd", default="")
    p.add_argument("--sesion", default="", help="prefijo común de los archivos (por defecto, fecha y hora)")
    p.add_argument("--carpeta", default=CARPETA)
    a = p.parse_args()
    os.makedirs(a.carpeta, exist_ok=True)
    {"config": cmd_config, "tramo": cmd_tramo, "ciclos": cmd_ciclos}[a.modo](a)


if __name__ == "__main__":
    sys.exit(main())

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
  py registrar_celda.py tramo --port COM7 --nombre c_ciclos --duracion 180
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


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modo", choices=["config", "tramo"])
    p.add_argument("--port", default="COM7")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--duracion", type=float, default=5.0)
    p.add_argument("--nombre", default="tramo")
    p.add_argument("--cmd", default="")
    p.add_argument("--sesion", default="", help="prefijo común de los archivos (por defecto, fecha y hora)")
    p.add_argument("--carpeta", default=CARPETA)
    a = p.parse_args()
    os.makedirs(a.carpeta, exist_ok=True)
    {"config": cmd_config, "tramo": cmd_tramo}[a.modo](a)


if __name__ == "__main__":
    sys.exit(main())

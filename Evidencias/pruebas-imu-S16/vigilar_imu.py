"""Vigila el ESP32 durante N minutos sin reiniciarlo.
Guarda todo en <salida>_raw.log (t_pc \\t linea) y un resumen por minuto en <salida>_minutos.csv."""
import serial, sys, time, collections

minutos = float(sys.argv[1]) if len(sys.argv) > 1 else 60
salida = sys.argv[2] if len(sys.argv) > 2 else "vigilancia"

s = serial.Serial(); s.port = "COM7"; s.baudrate = 115200; s.timeout = 0.5
s.dtr = False; s.rts = False; s.open()

t0 = time.time()
raw = open(salida + "_raw.log", "w", encoding="utf-8")
res = open(salida + "_minutos.csv", "w", encoding="utf-8")
res.write("minuto,hora,H,T1,T2,I_total,I_validas,E_BNO055,E_ToF,BNO_recup,ToF_recup,max_hueco_I_s,ultimo_roll\n")
res.flush()

def nuevo():
    return collections.Counter()

c = nuevo(); minuto = 1; ult_I = None; max_hueco = 0.0; roll = ""
while time.time() - t0 < minutos * 60:
    l = s.readline().decode("utf-8", "replace").strip()
    t = time.time() - t0
    if l:
        raw.write(f"{t:.3f}\t{l}\n")
        p = l.split(",")
        if l.startswith("H,"):
            c["H"] += 1
        elif l.startswith("T,") and len(p) == 6:
            c["T" + p[3]] += 1
        elif l.startswith("I,") and len(p) == 12:
            c["I"] += 1
            if p[4] == "1":
                c["Iok"] += 1
                if ult_I is not None:
                    max_hueco = max(max_hueco, t - ult_I)
                ult_I = t
                roll = p[5]
        elif l.startswith("E,"):
            c["E_BNO" if "BNO055" in l else "E_ToF" if "ToF" in l else "E_otro"] += 1
        elif l.startswith("# BNO055 RECUPERANDO"):
            c["BNOrec"] += 1
        elif l.startswith("# ToF RECUPERANDO"):
            c["ToFrec"] += 1
    if t >= minuto * 60:
        if ult_I is not None:
            max_hueco = max(max_hueco, t - ult_I)
        fila = (f"{minuto},{time.strftime('%H:%M:%S')},{c['H']},{c['T1']},{c['T2']},{c['I']},{c['Iok']},"
                f"{c['E_BNO']},{c['E_ToF']},{c['BNOrec']},{c['ToFrec']},{max_hueco:.2f},{roll}")
        res.write(fila + "\n"); res.flush(); raw.flush()
        print(fila, flush=True)
        c = nuevo(); minuto += 1; max_hueco = 0.0
s.close(); raw.close(); res.close()
print("FIN")

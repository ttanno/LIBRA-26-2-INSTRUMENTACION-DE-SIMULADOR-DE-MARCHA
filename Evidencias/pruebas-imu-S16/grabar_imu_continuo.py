"""Graba continuamente lo que envia el ESP32 (COM7) SIN reiniciarlo, para comparar el roll
contra la secuencia de angulos que ejecuta la Pi (ales/imu_vs_angulo.py).
Uso: py grabar_imu_continuo.py <minutos> <prefijo>
Salidas (en esta carpeta):
 - <prefijo>_raw.log : hora_pc_epoch \t hora_pc \t linea   (todo lo recibido)
 - <prefijo>_imu.csv : hora_pc_epoch,hora_pc,ok,roll,pitch,heading,sys,gyr,acc,mag
Cada 10 s imprime el ultimo roll. Se detiene antes si existe el archivo <prefijo>.stop"""
import serial, sys, time, os

minutos = float(sys.argv[1]) if len(sys.argv) > 1 else 20
prefijo = sys.argv[2] if len(sys.argv) > 2 else time.strftime("imu_%Y%m%d_%H%M")
carpeta = os.path.dirname(os.path.abspath(__file__))
base = os.path.join(carpeta, prefijo)

s = serial.Serial(); s.port = "COM7"; s.baudrate = 115200; s.timeout = 0.5
s.dtr = False; s.rts = False; s.open()
raw = open(base + "_raw.log", "w", encoding="utf-8")
imu = open(base + "_imu.csv", "w", encoding="utf-8")
imu.write("hora_pc_epoch,hora_pc,ok,roll,pitch,heading,sys,gyr,acc,mag\n")
t0 = time.time(); ult_print = t0; roll = ""; n = 0
print("GRABANDO", base, time.strftime("%H:%M:%S"), flush=True)
while time.time() - t0 < minutos * 60 and not os.path.exists(base + ".stop"):
    l = s.readline().decode("utf-8", "replace").strip()
    if not l:
        continue
    te = time.time(); th = time.strftime("%H:%M:%S", time.localtime(te)) + f".{int((te % 1) * 1000):03d}"
    raw.write(f"{te:.3f}\t{th}\t{l}\n")
    p = l.split(",")
    if l.startswith("I,") and len(p) == 12:
        imu.write(f"{te:.3f},{th},{p[4]},{p[5]},{p[6]},{p[7]},{p[8]},{p[9]},{p[10]},{p[11]}\n")
        n += 1
        if p[4] == "1":
            roll = p[5]
    elif l.startswith("#") or l.startswith("E,"):
        print(th, l, flush=True)
    if te - ult_print >= 10:
        raw.flush(); imu.flush(); ult_print = te
        print(th, "I:", n, "roll:", roll, flush=True)
s.close(); raw.close(); imu.close()
print("FIN", time.strftime("%H:%M:%S"), "lineas I:", n, flush=True)

"""Comprobacion de angulos del IMU contra inclinometro (punto por punto).
Uso: py medir_punto_imu.py <angulo_inclinometro_grados> [segundos=5]
Abre COM7 SIN reiniciar el ESP32, lee las lineas I durante N s y:
 - guarda todo lo recibido en comprobacion_angulos_raw.log (hora_pc \t angulo_inclinometro \t linea)
 - agrega una fila a comprobacion_angulos.csv con media y desviacion del roll (solo ok=1)."""
import serial, sys, time, statistics, os

ang = sys.argv[1]
seg = float(sys.argv[2]) if len(sys.argv) > 2 else 5
carpeta = os.path.dirname(os.path.abspath(__file__))
raw_f = os.path.join(carpeta, "comprobacion_angulos_raw.log")
csv_f = os.path.join(carpeta, "comprobacion_angulos.csv")

s = serial.Serial(); s.port = "COM7"; s.baudrate = 115200; s.timeout = 0.5
s.dtr = False; s.rts = False; s.open()
rolls, pitchs, total, cal = [], [], 0, ""
t0 = time.time()
with open(raw_f, "a", encoding="utf-8") as raw:
    while time.time() - t0 < seg:
        l = s.readline().decode("utf-8", "replace").strip()
        if not l:
            continue
        raw.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{ang}\t{l}\n")
        p = l.split(",")
        if l.startswith("I,") and len(p) == 12:
            total += 1
            if p[4] == "1":
                rolls.append(float(p[5])); pitchs.append(float(p[6]))
                cal = "/".join(p[8:12])
s.close()

nuevo = not os.path.exists(csv_f)
with open(csv_f, "a", encoding="utf-8") as c:
    if nuevo:
        c.write("hora,angulo_inclinometro,n_validas,n_total,roll_media,roll_desv,roll_min,roll_max,pitch_media,cal_sys_gyr_acc_mag\n")
    if rolls:
        fila = (f"{time.strftime('%Y-%m-%d %H:%M:%S')},{ang},{len(rolls)},{total},{statistics.mean(rolls):.2f},"
                f"{statistics.pstdev(rolls):.3f},{min(rolls):.2f},{max(rolls):.2f},{statistics.mean(pitchs):.2f},{cal}")
    else:
        fila = f"{time.strftime('%Y-%m-%d %H:%M:%S')},{ang},0,{total},,,,,,"
    c.write(fila + "\n")
print(fila)

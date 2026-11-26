"""
Visor de protocolo para pruebas de la celda + BNO055 junto con la AMTI
(sketch test_integracion_sensores.ino, sin modificarlo).

Muestra en letra grande la fuerza de la celda (tarada en el PC), el roll del
BNO055 frente a un angulo objetivo y un panel con la instruccion de cada fase,
su cuenta regresiva y beeps. Graba las lineas tal como llegan, con la hora del
PC, en el mismo formato _raw.log que visor_integracion.py, de modo que
    python log_integracion.py --analizar grabaciones/<archivo>_raw.log
sigue funcionando. Agrega lineas de comentario que el analizador ignora:
    # PC CABECERA ...   (primera linea: prueba, angulo, rep, trial AMTI, ...)
    # PC TARA offset_N=<valor>
    # PC FASE <etiqueta> <texto>
    # PC PAUSA / # PC REANUDA / # PC MAS5S / # PC FIN ...

Uso:
    python visor_protocolo.py --port COM7
    python visor_protocolo.py --simular            (sin ESP32, datos falsos)
    python visor_protocolo.py --simular --rapido   (tiempos de fase / 5)

TARAR: promedia 2 s de force_N SIN CARGA y resta ese offset en pantalla.
El firmware no se toca: el log conserva force_N crudo.

No usar al mismo tiempo que visor_integracion.py ni log_integracion.py.
"""

import argparse
import csv
import sys
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from queue import Queue, Empty

import numpy as np

try:
    import winsound
except ImportError:  # fuera de Windows
    winsound = None

VENTANA_S = 30.0
VENTANA_FREC_S = 5.0
MAX_PUNTOS = 2000
HUECO_MS = 200.0
TOL_ROLL = 0.5
TOL_CERO_N = 2.0
TARA_S = 2.0
TARA_VIGENCIA_S = 120.0
LIMITE_AMTI_S = 280.0
LARGOS = {"H": 5, "T": 6, "I": 12, "S": 13, "E": 6}
PRUEBAS = ["Escalones", "Ruido", "Fluencia", "Ciclos", "Pisada"]
ANGULOS = ["0", "-5", "-10", "-15", "+5", "+10"]
CARPETA = Path(__file__).resolve().parent / "grabaciones"


def cod_angulo(a: float) -> str:
    return f"{'m' if a < 0 else 'p'}{abs(int(round(a))):02d}"


# =======================================================================
# Fases: (etiqueta, texto, duracion_s, carga_simulada_N, nombre)
# =======================================================================

def construir_fases(prueba, n_esc=9, seg=10.0, k=1.0):
    def F(et, txt, d, carga, nombre):
        return (et, txt, d / k, carga, nombre)

    vacio = F("vacio", "SIN CARGA, no toques", 10, 0, "Vacio inicial")
    sync = [F("sync_pon", "PON LA PESA DE 10 kg", 3, 98, "Sincronizacion"),
            F("sync_quita", "QUITALA", 5, 0, "Sincronizacion")]
    fin = F("fin0", "SIN CARGA, no toques", 10, 0, "Vacio final")
    if prueba == "Escalones":
        paso = 500.0 / max(n_esc, 1)
        f = [vacio] + sync
        f += [F(f"c{i}", f"PON PESA {i} (centrada, sin golpear)", seg, i * paso,
                f"Escalon {i}/{n_esc} subida") for i in range(1, n_esc + 1)]
        f += [F("max", "CARGA MAXIMA, quieto", 10, n_esc * paso, "Carga maxima")]
        f += [F(f"d{i}", f"QUITA PESA {i}", seg, (i - 1) * paso,
                f"Escalon {n_esc - i + 1}/{n_esc} bajada") for i in range(n_esc, 0, -1)]
        return f + [fin]
    if prueba == "Ruido":
        return [F("vacio", "SIN CARGA, no toques", 30, 0, "Ruido en vacio")]
    if prueba == "Fluencia":
        return [vacio] + sync + [F("carga", "CARGA MAXIMA de una vez, quieto", 60, 500, "Fluencia"),
                                 F("fin0", "QUITA TODO, sin carga", 30, 0, "Recuperacion")]
    if prueba == "Ciclos":
        f = [vacio] + sync
        for i in range(1, 4):
            f += [F(f"c{i}", "CARGA ~50%", 8, 250, f"Ciclo {i}/3 carga"),
                  F(f"q{i}", "QUITA", 8, 0, f"Ciclo {i}/3 descarga")]
        return f + [fin]
    if prueba == "Pisada":
        f = [vacio] + sync
        for i in range(1, 11):
            f += [F(f"p{i}", "PISA", 1, 600, f"Pisada {i}/10"),
                  F(f"s{i}", "SUELTA", 3, 0, f"Pisada {i}/10 suelta")]
        return f + [fin]
    raise ValueError(prueba)


# =======================================================================
# Serial (real o simulado)
# =======================================================================

def hilo_lectura_serial(ser, cola: Queue, detener: threading.Event):
    import serial
    while not detener.is_set():
        try:
            linea = ser.readline().decode("utf-8", errors="replace").strip()
        except serial.SerialException:
            break
        if linea:
            cola.put((time.time(), linea))


class SerialSimulado:
    """Genera lineas H (~11.5 Hz), I (10 Hz) y S (1 Hz) como el sketch.
    La carga sigue a la fase actual del protocolo (ctx['carga']) y el roll
    al angulo objetivo (ctx['obj']) + un poco con la carga."""

    ESCALA = 0.00022598
    TARA = 394575

    def __init__(self, ctx):
        self.ctx = ctx
        self.t0 = time.monotonic()
        self.n = 0
        self.F = 0.0
        self.t_F = 0.0
        self.rng = np.random.default_rng(1)
        self.pend = deque(self._reporte())
        self.prox = {"H": 0.05, "I": 0.0, "S": 1.0}
        self.cnt = {"H": 0, "I": 0}
        self.lock = threading.Lock()

    def _reporte(self):
        return ["# === T-INT2 Adquisicion simultanea (celda + 2x ToF + BNO055) === [SIMULADO]",
                "# CONFIG baud=115200 tof_periodo_ms=100 tof_budget_us=50000 imu_periodo_ms=100 "
                "hx711_sps_esperado=10 i2c_wire_hz=100000 i2c_wire1_hz=100000",
                "# INIT HX711=OK ToF1=FALLA ToF2=FALLA BNO055=OK",
                f"# CAL HX711 tara=1 calibrado=1 escala_N_por_cuenta={self.ESCALA:.8f}",
                "# FORMATO H,n,t_us,raw,force_N",
                "# FORMATO I,n,t_us,dur_us,ok,roll,pitch,heading,sys,gyr,acc,mag",
                "# LISTO"]

    def write(self, b):
        with self.lock:
            for c in b.decode():
                if c == "i":
                    self.pend.extend(self._reporte())
                elif c == "r":
                    self.cnt = {"H": 0, "I": 0}
                    self.pend.append("# CONTADORES REINICIADOS")

    def close(self):
        pass

    def readline(self):
        with self.lock:
            if self.pend:
                return (self.pend.popleft() + "\n").encode()
        tipo = min(self.prox, key=self.prox.get)
        espera = self.prox[tipo] - (time.monotonic() - self.t0)
        if espera > 0:
            time.sleep(espera)
        t = self.prox[tipo]
        self.prox[tipo] += {"H": 1 / 11.5, "I": 0.1, "S": 1.0}[tipo]
        self.n += 1
        t_us = int(t * 1e6) & 0xFFFFFFFF
        # carga con retardo de primer orden (tau 0.15 s)
        objetivo = float(self.ctx.get("carga", 0.0))
        self.F += (objetivo - self.F) * min(1.0, (t - self.t_F) / 0.15)
        self.t_F = t
        if tipo == "H":
            self.cnt["H"] += 1
            f = 10.0 + self.F + self.rng.normal(0, 0.3)
            raw = int(f / self.ESCALA) + self.TARA
            s = f"H,{self.n},{t_us},{raw},{f:.3f}"
        elif tipo == "I" and self.ctx.get("falla_imu") and 6.0 <= t < 7.0:
            # (pruebas) BNO055 reiniciado: todo en cero; al final, aviso del firmware
            self.cnt["I"] += 1
            s = f"I,{self.n},{t_us},2100,1,0.00,0.00,0.00,0,0,0,0"
            if t + 0.1 >= 7.0:
                with self.lock:
                    self.pend.append("# BNO055 RECUPERANDO motivo=ceros detalle=5 n=1")
                    self.pend.append("# BNO055 RECUPERADO tras 1900 ms")
        elif tipo == "I":
            self.cnt["I"] += 1
            roll = float(self.ctx.get("obj", 0.0)) + 0.15 + 0.004 * self.F + self.rng.normal(0, 0.03)
            pitch = 179.5 + self.rng.normal(0, 0.4)
            if pitch > 180:
                pitch -= 360
            s = f"I,{self.n},{t_us},2100,1,{roll:.2f},{pitch:.2f},300.50,3,3,3,3"
        else:
            s = f"S,{self.n},{t_us},{self.cnt['H']},0,0,{self.cnt['I']},0,0,0,0,5000,0"
        return (s + "\n").encode()


# =======================================================================
# Aplicacion
# =======================================================================

def beep(tipo):
    if winsound is None:
        return

    def _b():
        try:
            if tipo == "aviso":
                winsound.Beep(1000, 150)
            else:
                winsound.Beep(1600, 450)
        except RuntimeError:
            pass
    threading.Thread(target=_b, daemon=True).start()


class Visor:
    def __init__(self, ser, ctx_sim, rapido, plt):
        self.ser = ser
        self.ctx = ctx_sim            # se comparte con el simulador (carga / obj)
        self.k = 5.0 if rapido else 1.0
        self.plt = plt
        self.cola: Queue = Queue()
        self.detener = threading.Event()
        threading.Thread(target=hilo_lectura_serial, args=(ser, self.cola, self.detener), daemon=True).start()

        self.t0 = time.time()
        self.fza = (deque(maxlen=MAX_PUNTOS), deque(maxlen=MAX_PUNTOS))   # crudo force_N
        self.roll = (deque(maxlen=MAX_PUNTOS), deque(maxlen=MAX_PUNTOS))
        self.lleg = {"H": deque(maxlen=200), "I": deque(maxlen=200)}
        self.ult_tus = {"H": None, "I": None}
        self.ult_I = None
        self.S = None
        self.n_E = 0
        self.huecos_vivo = {"H": 0, "I": 0}
        self.corruptas_vivo = 0
        self.imu_inval_vivo = 0        # lineas I con ok=0 o todo en cero
        self.imu_reinicios_vivo = 0    # "# BNO055 RECUPERANDO" del firmware
        self.t_I_valida = None         # ultima I valida (s desde t0)
        self.imu_alarma = False

        self.offset = 0.0
        self.t_tara = None
        self.tara_hasta = None
        self.tara_buf = []
        self.mensaje = ""

        self.estado = "idle"          # idle | armado | corriendo | fin
        self.pausa = False
        self.f = None
        self.fases = []
        self.idx = -1
        self.rest = 0.0
        self.trans = 0.0
        self.prebeep = False
        self.t_last = time.monotonic()
        self.resultado = None
        self._construir_ui()

    # ------------------------------------------------------------------
    def _construir_ui(self):
        plt = self.plt
        from matplotlib.widgets import Button, RadioButtons, TextBox
        self.fig = fig = plt.figure(figsize=(16, 9))
        fig.canvas.manager.set_window_title("LIBRA - visor de protocolo (celda + roll)")

        self.ax_f = fig.add_axes([0.05, 0.585, 0.47, 0.33])
        self.ax_r = fig.add_axes([0.05, 0.215, 0.47, 0.33], sharex=self.ax_f)
        (self.l_f,) = self.ax_f.plot([], [], color="tab:orange", lw=2)
        (self.l_r,) = self.ax_r.plot([], [], color="tab:red", lw=2)
        self.l_obj = self.ax_r.axhline(0, color="tab:green", ls="--", lw=1.2)
        self.band = None
        self.ax_f.set_ylabel("Fuerza celda (N, tarada)", fontsize=13)
        self.ax_r.set_ylabel("Roll (°)", fontsize=13)
        self.ax_r.set_xlabel("tiempo (s)", fontsize=12)
        for ax in (self.ax_f, self.ax_r):
            ax.grid(True, alpha=0.3)
            ax.tick_params(labelsize=12)
        self.ax_f.tick_params(labelbottom=False)

        # barra de estado
        self.t_estado = fig.text(0.01, 0.975, "", fontsize=12, family="monospace", va="center",
                                 bbox=dict(boxstyle="round", facecolor="#f2f2f2", edgecolor="0.7"))
        # numeros grandes (derecha)
        X = 0.555
        fig.text(X, 0.905, "FUERZA", fontsize=16, color="0.35")
        self.t_F = fig.text(X, 0.83, "---", fontsize=60, weight="bold", va="center")
        fig.text(X, 0.75, "ROLL", fontsize=16, color="0.35")
        self.t_R = fig.text(X, 0.685, "---", fontsize=54, weight="bold", va="center")
        self.t_obj = fig.text(0.80, 0.70, "", fontsize=20, va="center")
        self.t_sys = fig.text(X, 0.625, "", fontsize=17, va="center", weight="bold")
        self.t_cal = fig.text(X + 0.075, 0.625, "", fontsize=17, va="center")

        # panel de protocolo
        fig.patches.append(self.plt.Rectangle((X - 0.008, 0.215), 0.45, 0.385, transform=fig.transFigure,
                                              facecolor="#fafafa", edgecolor="0.6", zorder=-1))
        self.t_fase = fig.text(X, 0.575, "", fontsize=20, va="center", color="0.25")
        self.t_instr = fig.text(X, 0.49, "", fontsize=40, weight="bold", va="center")
        self.t_sub = fig.text(X, 0.425, "", fontsize=22, va="center", color="0.3")
        self.t_cuenta = fig.text(X, 0.32, "", fontsize=64, weight="bold", va="center")
        self.t_tiempos = fig.text(X + 0.17, 0.32, "", fontsize=17, va="center", family="monospace")
        self.t_aviso = fig.text(X, 0.24, "", fontsize=14, va="center", color="tab:red")

        # controles (abajo)
        def radio(rect, titulo, opciones):
            ax = fig.add_axes(rect)
            ax.set_title(titulo, fontsize=11, loc="left")
            r = RadioButtons(ax, opciones, active=0)
            for t in r.labels:
                t.set_fontsize(11)
            return r

        self.r_prueba = radio([0.005, 0.005, 0.085, 0.155], "Prueba", PRUEBAS)
        self.r_ang = radio([0.095, 0.005, 0.06, 0.155], "Angulo obj.", ANGULOS)
        self.r_rep = radio([0.16, 0.06, 0.045, 0.10], "Rep.", ["1", "2", "3"])

        def caja(rect, etiqueta, inicial):
            ax = fig.add_axes(rect)
            tb = TextBox(ax, etiqueta, initial=inicial)
            tb.label.set_fontsize(11)
            tb.text_disp.set_fontsize(12)
            return tb

        self.c_suf = caja([0.185, 0.012, 0.025, 0.04], "suf. ", "")
        self.c_nesc = caja([0.29, 0.11, 0.045, 0.04], "N escalones ", "9")
        self.c_seg = caja([0.29, 0.06, 0.045, 0.04], "s/escalon ", "10")
        self.c_trial = caja([0.29, 0.01, 0.045, 0.04], "Trial AMTI ", "")
        self.c_notas = caja([0.395, 0.06, 0.18, 0.04], "Notas ", "")
        self.c_mec = caja([0.445, 0.11, 0.07, 0.04], "Mecanismo ", "D11")

        def boton(rect, txt, color, cb):
            ax = fig.add_axes(rect)
            b = Button(ax, txt, color=color, hovercolor="0.95")
            b.label.set_fontsize(15)
            b.label.set_weight("bold")
            b.on_clicked(cb)
            return b

        self.b_tara = boton([0.60, 0.035, 0.085, 0.09], "TARAR", "#cfe3ff", lambda _: self.tarar())
        self.b_ini = boton([0.695, 0.035, 0.11, 0.09], "INICIAR", "#c9f0c9", lambda _: self.iniciar())
        self.b_pausa = boton([0.815, 0.035, 0.065, 0.09], "PAUSA", "0.88", lambda _: self.toggle_pausa())
        self.b_mas5 = boton([0.885, 0.035, 0.04, 0.09], "+5 s", "0.88", lambda _: self.mas5())
        self.b_abort = boton([0.93, 0.035, 0.067, 0.09], "ABORTAR", "#f5b5b5", lambda _: self.abortar())
        self.b_abort.label.set_fontsize(13)

    # ------------------------------------------------------------------
    def params(self):
        def num(tb, defecto, tipo=float):
            try:
                return tipo(tb.text.strip())
            except ValueError:
                return defecto
        prueba = self.r_prueba.value_selected
        ang = float(self.r_ang.value_selected)
        rep = self.r_rep.value_selected + self.c_suf.text.strip()
        n = max(1, num(self.c_nesc, 9, int))
        seg = max(1.0, num(self.c_seg, 10.0))
        return prueba, ang, rep, n, seg

    def fases_actuales(self):
        prueba, _, _, n, seg = self.params()
        return construir_fases(prueba, n, seg, self.k)

    def roll_actual(self, s=2.0):
        ahora = time.time() - self.t0
        v = [r for t, r in zip(*self.roll) if ahora - t <= s]
        return float(np.mean(v)) if v else None

    def marca(self, texto):
        if self.f is not None:
            self.f.write(f"{time.time() - self.t_ini:.3f}\t{texto}\n")

    # ------------------------------------------------------------------ botones
    def tarar(self):
        if self.estado == "corriendo" and self.fases[self.idx][3] != 0:
            self.mensaje = "TARA: la fase actual tiene carga; tara solo SIN CARGA"
            return
        self.tara_buf = []
        self.tara_hasta = time.time() + TARA_S
        self.mensaje = "TARANDO... no toques (2 s)"

    def iniciar(self):
        if self.estado in ("idle", "fin"):
            prueba, ang, rep, n, seg = self.params()
            avisos = []
            if self.ult_I is None or self.ult_I["sys"] != 3:
                avisos.append(f"BNO sys = {self.ult_I['sys'] if self.ult_I else '?'} (no es 3)")
            r = self.roll_actual()
            if r is None or abs(r - ang) > TOL_ROLL:
                avisos.append(f"roll {'?' if r is None else f'{r:+.2f}'}° fuera de {ang:+.0f} ± {TOL_ROLL}°")
            if self.t_tara is None or time.time() - self.t_tara > TARA_VIGENCIA_S:
                avisos.append("no se taro en los ultimos 2 min")
            dur = sum(x[2] for x in self.fases_actuales())
            if dur > LIMITE_AMTI_S:
                avisos.append(f"duracion {dur:.0f} s > {LIMITE_AMTI_S:.0f} s: el trial AMTI de 300 s se cortaria")
            self.avisos_inicio = avisos
            self.estado = "armado"
            self.b_ini.label.set_text("OK: AMTI\narrancado")
            self.mensaje = ""
        elif self.estado == "armado":
            self.empezar()

    def toggle_pausa(self):
        if self.estado != "corriendo":
            return
        self.pausa = not self.pausa
        self.marca("# PC PAUSA" if self.pausa else "# PC REANUDA")
        self.b_pausa.label.set_text("SEGUIR" if self.pausa else "PAUSA")

    def mas5(self):
        if self.estado != "corriendo":
            return
        self.rest += 5.0
        if self.rest > 3.0:
            self.prebeep = False
        self.marca(f"# PC MAS5S {self.fases[self.idx][0]}")

    def abortar(self):
        if self.estado == "armado":
            self.estado = "idle"
            self.b_ini.label.set_text("INICIAR")
        elif self.estado == "corriendo":
            self.terminar(abortado=True)

    # ------------------------------------------------------------------ protocolo
    def empezar(self):
        prueba, ang, rep, n, seg = self.params()
        CARPETA.mkdir(exist_ok=True)
        self.inicio_dt = datetime.now()
        self.meta = dict(prueba=prueba, ang=ang, rep=rep, n=n, seg=seg,
                         trial=self.c_trial.text.strip(), notas=self.c_notas.text.strip(),
                         mec="".join(ch if ch.isalnum() or ch in "-." else "-"
                                     for ch in self.c_mec.text.strip()) or "sinmec")
        self.ruta_part = CARPETA / f"_en_curso_{self.inicio_dt:%Y%m%d_%H%M%S}.part"
        self.f = open(self.ruta_part, "w", encoding="utf-8")
        self.t_ini = time.time()
        self.f.write(f"{0.0:.3f}\t# PC INICIO_REGISTRO\n")
        self.ser.write(b"i\n")
        self.ser.write(b"r\n")
        if self.t_tara is not None:
            self.marca(f"# PC TARA offset_N={self.offset:.4f} (tomada {time.time() - self.t_tara:.0f} s antes de iniciar)")
        else:
            self.marca("# PC TARA offset_N=0.0000 (sin tarar)")
        for a in self.avisos_inicio:
            self.marca(f"# PC AVISO_INICIO {a}")
        self.rec = {"H": [], "I": [], "corruptas": 0, "huecos": {"H": 0, "I": 0}, "E": 0,
                    "tus": {"H": None, "I": None}, "I_total": 0, "I_inval": 0, "imu_reinicios": 0}
        self.fases = self.fases_actuales()
        self.idx = -1
        self.rest = 0.0
        self.trans = 0.0
        self.pausa = False
        self.estado = "corriendo"
        self.b_ini.label.set_text("INICIAR")
        self.resultado = None
        self.t_last = time.monotonic()
        self.siguiente_fase()

    def siguiente_fase(self):
        self.idx += 1
        if self.idx >= len(self.fases):
            self.terminar()
            return
        et, txt, dur, carga, nombre = self.fases[self.idx]
        self.rest += dur
        self.prebeep = False
        self.ctx["carga"] = carga
        self.marca(f"# PC FASE {et} {txt}")
        beep("cambio")

    def avanzar_reloj(self):
        ahora = time.monotonic()
        dt = ahora - self.t_last
        self.t_last = ahora
        if self.estado != "corriendo" or self.pausa:
            return
        self.rest -= dt
        self.trans += dt
        dur = self.fases[self.idx][2]
        if not self.prebeep and self.rest <= 3.0 and dur > 3.5 and self.idx + 1 <= len(self.fases):
            self.prebeep = True
            beep("aviso")
        while self.estado == "corriendo" and self.rest <= 0:
            self.siguiente_fase()

    def terminar(self, abortado=False):
        m = self.meta
        rec = self.rec
        ultima = self.idx if abortado else len(self.fases) - 1
        # roll inicial: 10 s de la primera fase (vacio)
        r_ini = [r for (ph, t, r, sys_) in rec["I"] if ph == 0]
        t_ph0 = [t for (ph, t, r, sys_) in rec["I"] if ph == 0]
        if t_ph0:
            r_ini = [r for (ph, t, r, sys_) in rec["I"] if ph == 0 and t - t_ph0[0] <= 10.0]
        roll_ini = float(np.mean(r_ini)) if r_ini else float("nan")
        Ht = [(t, f - self.offset) for (ph, t, f) in rec["H"]]
        fmax = max((f for _, f in Ht), default=float("nan"))
        fin_v = [(t, f) for (ph, t, f) in rec["H"] if ph == ultima]
        if fin_v:
            t_fin = fin_v[-1][0]
            fin_v = [f - self.offset for t, f in fin_v if t_fin - t <= 3.0]
        cero_fin = float(np.mean(fin_v)) if fin_v else float("nan")
        sys_malos = sum(1 for (_, _, _, s) in rec["I"] if s != 3)

        fallos = []
        if abortado:
            fallos.append("abortado")
        if self.t_tara is None:
            fallos.append("sin tara")
        if not (abs(cero_fin) <= TOL_CERO_N):
            fallos.append(f"vacio final {cero_fin:+.2f} N (> ±{TOL_CERO_N:.0f} N)")
        nh = rec["huecos"]["H"] + rec["huecos"]["I"]
        if nh:
            fallos.append(f"huecos >200 ms: H {rec['huecos']['H']}, I {rec['huecos']['I']}")
        if rec["corruptas"]:
            fallos.append(f"{rec['corruptas']} lineas corruptas")
        if rec["imu_reinicios"]:
            fallos.append(f"IMU reiniciado {rec['imu_reinicios']} vez/veces durante la prueba")
        if rec["I_total"] and rec["I_inval"] / rec["I_total"] > 0.05:
            fallos.append(f"IMU invalidas {rec['I_inval']}/{rec['I_total']} (> 5 %)")
        if not rec["I"]:
            fallos.append("sin datos de IMU")
        elif sys_malos:
            fallos.append(f"sys<3 en {sys_malos}/{len(rec['I'])} muestras")
        if not (abs(roll_ini - m["ang"]) <= TOL_ROLL):
            fallos.append(f"roll inicial {roll_ini:+.2f}° vs obj {m['ang']:+.0f}° (> ±{TOL_ROLL}°)")
        veredicto = "OK" if not fallos else "REPETIR"
        self.marca(f"# PC IMU total={rec['I_total']} invalidas={rec['I_inval']} reinicios={rec['imu_reinicios']}")
        self.marca(f"# PC FIN veredicto={veredicto} fallos={' | '.join(fallos) or '-'}")
        self.f.close()
        self.f = None

        nombre = (f"{self.inicio_dt:%Y%m%d_%H%M%S}_{m['prueba'].lower()}_{cod_angulo(m['ang'])}_r{m['rep']}"
                  f"_{m['mec']}{'_abortado' if abortado else ''}_raw.log")
        ruta = CARPETA / nombre
        cab = (f"{0.0:.3f}\t# PC CABECERA mecanismo={m['mec']} prueba={m['prueba']} angulo={m['ang']:+.0f} rep={m['rep']} "
               f"trial_amti={m['trial'] or '-'} offset_N={self.offset:.4f} roll_inicial={roll_ini:+.3f} "
               f"n_escalones={m['n']} seg_escalon={m['seg']:g} rapido={self.k:g} "
               f"inicio={self.inicio_dt:%Y-%m-%d %H:%M:%S} notas={m['notas'] or '-'}\n")
        with open(ruta, "w", encoding="utf-8") as g:
            g.write(cab)
            g.write(self.ruta_part.read_text(encoding="utf-8"))
        self.ruta_part.unlink()

        reg = CARPETA / f"registro_{self.inicio_dt:%Y%m%d}.csv"
        nuevo = not reg.exists()
        with open(reg, "a", newline="", encoding="utf-8-sig" if nuevo else "utf-8") as g:
            w = csv.writer(g)
            if nuevo:
                w.writerow(["hora", "prueba", "angulo", "rep", "roll_inicial", "trial_amti", "archivo",
                            "fuerza_max_N", "veredicto", "criterios_fallidos", "notas", "mecanismo"])
            w.writerow([f"{self.inicio_dt:%H:%M:%S}", m["prueba"], f"{m['ang']:+.0f}", m["rep"],
                        f"{roll_ini:.3f}", m["trial"], nombre, f"{fmax:.1f}", veredicto,
                        " | ".join(fallos), m["notas"], m["mec"]])
        self.resultado = (veredicto, fallos, nombre)
        print(f"[visor] {veredicto} -> {ruta}" + (f"  fallos: {'; '.join(fallos)}" if fallos else ""))
        print(f"[visor] fila agregada a {reg}")
        self.estado = "fin"
        self.pausa = False
        self.ctx["carga"] = 0.0
        self.b_pausa.label.set_text("PAUSA")
        beep("cambio")

    # ------------------------------------------------------------------ datos
    def procesar(self, t_pc, linea):
        grabando = self.f is not None
        if grabando:
            self.f.write(f"{t_pc - self.t_ini:.3f}\t{linea}\n")
        if linea.startswith("#"):
            if not linea.startswith("# FORMATO"):
                print(f"[ESP32] {linea}")
            if linea.startswith("# BNO055 RECUPERANDO"):
                self.imu_reinicios_vivo += 1
                if grabando:
                    self.rec["imu_reinicios"] += 1
                self.mensaje = f"IMU REINICIADO por el firmware ({self.imu_reinicios_vivo}): {linea[2:]}"
                beep("aviso")
            return
        c = linea.split(",")
        tipo = c[0]
        if tipo not in LARGOS or len(c) != LARGOS[tipo]:
            self.corruptas_vivo += 1
            if grabando:
                self.rec["corruptas"] += 1
            return
        t = t_pc - self.t0
        ph = self.idx if self.estado == "corriendo" else -1
        try:
            if tipo in ("H", "I"):
                tus = int(c[2])
                prev = self.ult_tus[tipo]
                if prev is not None:
                    d = (tus - prev) % (2 ** 32)
                    if d / 1000.0 > HUECO_MS:
                        self.huecos_vivo[tipo] += 1
                self.ult_tus[tipo] = tus
                self.lleg[tipo].append(t)
                if grabando:
                    p = self.rec["tus"][tipo]
                    if p is not None and ((tus - p) % (2 ** 32)) / 1000.0 > HUECO_MS:
                        self.rec["huecos"][tipo] += 1
                    self.rec["tus"][tipo] = tus
            if tipo == "H":
                f = float(c[4])
                self.fza[0].append(t)
                self.fza[1].append(f)
                if self.tara_hasta is not None:
                    self.tara_buf.append(f)
                if grabando:
                    self.rec["H"].append((ph, t, f))
            elif tipo == "I":
                if grabando:
                    self.rec["I_total"] += 1
                ceros = (float(c[5]) == 0.0 and float(c[6]) == 0.0 and float(c[7]) == 0.0
                         and c[8:12] == ["0", "0", "0", "0"])
                if c[4] != "1" or ceros:
                    self.imu_inval_vivo += 1
                    if grabando:
                        self.rec["I_inval"] += 1
                else:
                    self.t_I_valida = t
                    roll = float(c[5])
                    self.ult_I = dict(roll=roll, pitch=float(c[6]), sys=int(c[8]), gyr=int(c[9]),
                                      acc=int(c[10]), mag=int(c[11]))
                    self.roll[0].append(t)
                    self.roll[1].append(roll)
                    if grabando:
                        self.rec["I"].append((ph, t, roll, int(c[8])))
            elif tipo == "S":
                self.S = [int(x) for x in c[3:]]
            elif tipo == "E":
                self.n_E += 1
                if grabando:
                    self.rec["E"] += 1
                print(f"[ESP32] {linea}")
        except ValueError:
            self.corruptas_vivo += 1
            if grabando:
                self.rec["corruptas"] += 1

    # ------------------------------------------------------------------ pantalla
    def tick(self, _frame=None):
        try:
            while True:
                self.procesar(*self.cola.get_nowait())
        except Empty:
            pass
        if self.tara_hasta is not None and time.time() >= self.tara_hasta:
            self.tara_hasta = None
            if len(self.tara_buf) >= 5:
                self.offset = float(np.mean(self.tara_buf))
                self.t_tara = time.time()
                self.mensaje = f"TARA ok: offset {self.offset:+.3f} N (sd {np.std(self.tara_buf):.2f} N, n={len(self.tara_buf)})"
                self.marca(f"# PC TARA offset_N={self.offset:.4f}")
            else:
                self.mensaje = "TARA fallo: no llegaron lineas H"
        self.avanzar_reloj()
        self.dibujar()

    def dibujar(self):
        ahora = time.time() - self.t0
        prueba, ang, rep, n, seg = self.params()
        self.ctx["obj"] = ang

        tf = np.asarray(self.fza[0]); vf = np.asarray(self.fza[1]) - self.offset
        self.l_f.set_data(tf, vf)
        self.l_r.set_data(self.roll[0], self.roll[1])
        self.l_obj.set_ydata([ang, ang])
        x0, x1 = max(0.0, ahora - VENTANA_S), max(ahora, VENTANA_S)
        self.ax_r.set_xlim(x0, x1)
        for ax, (tt, vv) in ((self.ax_f, (tf, vf)), (self.ax_r, (np.asarray(self.roll[0]), np.asarray(self.roll[1])))):
            m = tt >= x0
            if np.any(m):
                lo, hi = float(np.min(vv[m])), float(np.max(vv[m]))
                if ax is self.ax_r:
                    lo, hi = min(lo, ang - 1), max(hi, ang + 1)
                else:
                    lo, hi = min(lo, -5), max(hi, 20)
                pad = 0.08 * (hi - lo)
                ax.set_ylim(lo - pad, hi + pad)

        # numeros grandes
        if len(vf):
            self.t_F.set_text(f"{vf[-1]:+7.1f} N")
            self.t_F.set_color("0.1" if self.t_tara else "tab:red")
        imu_ok = self.t_I_valida is not None and ahora - self.t_I_valida <= 0.6
        if self.ult_I and not imu_ok:
            self.t_R.set_text("SIN IMU")
            self.t_R.set_color("tab:red")
            self.t_obj.set_text("reiniciado o\nsin datos")
            self.t_obj.set_color("tab:red")
            self.t_sys.set_text("")
            self.t_cal.set_text("")
            if not self.imu_alarma:
                self.imu_alarma = True
                beep("aviso")
        elif self.ult_I:
            self.imu_alarma = False
            r = self.ult_I["roll"]
            d = r - ang
            col = "tab:green" if abs(d) <= TOL_ROLL else "tab:red"
            self.t_R.set_text(f"{r:+6.2f}°")
            self.t_R.set_color(col)
            self.t_obj.set_text(f"obj {ang:+.0f}°\ndif {d:+.2f}°")
            self.t_obj.set_color(col)
            s = self.ult_I
            self.t_sys.set_text(f"sys {s['sys']}")
            self.t_sys.set_color("tab:green" if s["sys"] == 3 else "tab:red")
            self.t_cal.set_text(f"gyr {s['gyr']}  acc {s['acc']}  mag {s['mag']}   "
                                f"pitch {s['pitch'] % 360:6.1f}°")

        # panel de protocolo
        dur_total = sum(x[2] for x in (self.fases if self.estado == "corriendo" else self.fases_actuales()))
        if self.estado == "corriendo":
            et, txt, dur, carga, nombre = self.fases[self.idx]
            principal, _, sub = txt.partition(" (")
            self.t_fase.set_text(f"Fase {self.idx + 1}/{len(self.fases)} · {nombre}"
                                 + ("   [PAUSA]" if self.pausa else ""))
            self.t_instr.set_text(principal)
            self.t_instr.set_color("tab:blue" if carga == 0 else "tab:purple")
            self.t_sub.set_text(f"({sub}" if sub else "")
            self.t_cuenta.set_text(f"{max(self.rest, 0):4.1f}")
            self.t_cuenta.set_color("tab:red" if self.rest <= 3 else "0.1")
            if self.idx + 1 < len(self.fases):
                prox = "luego: " + self.fases[self.idx + 1][1].partition(" (")[0]
            else:
                prox = "luego: FIN"
            rest_total = max(self.rest, 0) + sum(x[2] for x in self.fases[self.idx + 1:])
            self.t_tiempos.set_text(f"transcurrido {self.trans:5.0f} s\nrestante     {rest_total:5.0f} s\n{prox}")
            self.t_aviso.set_text(self.mensaje)
        elif self.estado == "armado":
            self.t_fase.set_text(f"{prueba} · ang {ang:+.0f}° · r{rep} · duracion {dur_total:.0f} s")
            self.t_instr.set_text("Arranca el trial AMTI")
            self.t_instr.set_color("tab:orange")
            self.t_sub.set_text("y presiona OK (ABORTAR para cancelar)")
            self.t_cuenta.set_text("")
            self.t_tiempos.set_text("")
            self.t_aviso.set_text("AVISOS: " + "; ".join(self.avisos_inicio) if self.avisos_inicio
                                  else "Verificaciones OK")
            self.t_aviso.set_color("tab:red" if self.avisos_inicio else "tab:green")
        elif self.estado == "fin" and self.resultado:
            v, fallos, nombre = self.resultado
            self.t_fase.set_text(nombre)
            self.t_instr.set_text(v)
            self.t_instr.set_color("tab:green" if v == "OK" else "tab:red")
            self.t_sub.set_text("")
            self.t_cuenta.set_text("")
            self.t_tiempos.set_text("")
            self.t_aviso.set_text("\n".join(fallos) if fallos else "todos los criterios cumplen")
            self.t_aviso.set_color("tab:red" if fallos else "tab:green")
        else:
            self.t_fase.set_text(f"{prueba} · ang {ang:+.0f}° · r{rep} · mec {self.c_mec.text.strip()}")
            self.t_instr.set_text("TARAR sin carga, luego INICIAR")
            self.t_instr.set_color("0.3")
            self.t_sub.set_text(f"Duracion total {dur_total:.0f} s"
                                + ("  >280 s: EL TRIAL AMTI SE CORTARIA" if dur_total > LIMITE_AMTI_S else ""))
            self.t_sub.set_color("tab:red" if dur_total > LIMITE_AMTI_S else "0.3")
            self.t_cuenta.set_text("")
            self.t_tiempos.set_text("")
            self.t_aviso.set_text(self.mensaje)
            self.t_aviso.set_color("tab:red" if "fallo" in self.mensaje else "0.2")

        # barra de estado
        def fr(k):
            return sum(1 for x in self.lleg[k] if ahora - x <= VENTANA_FREC_S) / VENTANA_FREC_S
        s = self.S
        err = f"errESP H {s[4]} I {s[7]}" if s else "errESP ?"
        txt = (f"H {fr('H'):4.1f} Hz | I {fr('I'):4.1f} Hz | huecos>200ms H {self.huecos_vivo['H']} I {self.huecos_vivo['I']} | "
               f"{err} | E {self.n_E} | corruptas {self.corruptas_vivo} | IMU inval {self.imu_inval_vivo} reinic {self.imu_reinicios_vivo} | tara {self.offset:+.2f} N"
               + (f" hace {time.time() - self.t_tara:.0f} s" if self.t_tara else " (SIN TARA)"))
        if self.f is not None:
            txt = f"● GRABANDO {time.time() - self.t_ini:4.0f} s | " + txt
            self.f.flush()
        self.t_estado.set_text(txt)
        self.t_estado.set_color("red" if self.f is not None else "black")

    def cerrar(self):
        if self.estado == "corriendo":
            self.terminar(abortado=True)
        self.detener.set()
        try:
            self.ser.close()
        except Exception:
            pass


# =======================================================================

def main():
    ap = argparse.ArgumentParser(description="Visor de protocolo: celda + roll + fases (test_integracion_sensores.ino)")
    ap.add_argument("--port", default="COM7")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--simular", action="store_true", help="sin ESP32: datos falsos")
    ap.add_argument("--rapido", action="store_true", help="divide los tiempos de fase entre 5 (pruebas)")
    ap.add_argument("--auto", choices=PRUEBAS, help="(pruebas) corre sola esa prueba sin ventana y sale")
    ap.add_argument("--captura", help="(con --auto) guarda una captura PNG a mitad de la prueba")
    ap.add_argument("--sim-falla-imu", action="store_true", help="(con --simular) BNO055 en cero entre 6 y 7 s")
    ap.add_argument("--carpeta", help="carpeta de salida (default: grabaciones/ junto a este script)")
    args = ap.parse_args()
    global CARPETA
    if args.carpeta:
        CARPETA = Path(args.carpeta)

    import matplotlib
    if args.auto:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ctx = {"carga": 0.0, "obj": 0.0, "falla_imu": args.sim_falla_imu}
    if args.simular:
        ser = SerialSimulado(ctx)
        print("[visor] MODO SIMULADO (sin ESP32)")
    else:
        import serial
        try:
            ser = serial.Serial(args.port, args.baud, timeout=1)
        except serial.SerialException as e:
            print(f"No se pudo abrir {args.port}: {e}")
            sys.exit(1)
        print(f"Conectado a {args.port} @ {args.baud}. Cierra la ventana para salir (si hay prueba en curso se guarda como _abortado).")

    v = Visor(ser, ctx, args.rapido, plt)

    if args.auto:
        v.r_prueba.set_active(PRUEBAS.index(args.auto))
        t_ini = time.time()
        paso = 0
        capturado = False
        while True:
            v.tick()
            el = time.time() - t_ini
            if paso == 0 and el > 1.5:
                v.tarar(); paso = 1
            elif paso == 1 and v.t_tara is not None:
                v.iniciar(); print("[auto] avisos:", v.avisos_inicio); v.iniciar(); paso = 2
            elif paso == 2:
                if args.captura and not capturado and v.idx >= len(v.fases) // 2:
                    v.fig.savefig(args.captura, dpi=80); capturado = True
                if v.estado == "fin":
                    if args.captura:
                        v.fig.savefig(args.captura.replace(".png", "_fin.png"), dpi=80)
                    break
            time.sleep(0.1)
        v.cerrar()
        return

    from matplotlib.animation import FuncAnimation
    anim = FuncAnimation(v.fig, v.tick, interval=100, cache_frame_data=False)  # noqa: F841
    try:
        mng = plt.get_current_fig_manager()
        mng.window.state("zoomed")
    except Exception:
        pass
    try:
        plt.show()
    finally:
        v.cerrar()


if __name__ == "__main__":
    main()

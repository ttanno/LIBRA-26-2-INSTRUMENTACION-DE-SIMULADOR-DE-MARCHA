# P-45: une P-44 (tof1_20261124_124622) y la ampliacion hacia el tope (tof1_20261124_150705), ToF2.
# (1) evalua la correccion de P-44 en las tomas nuevas; (2) ajusta una recta con las dos sesiones.
# Correr desde Evidencias/pruebas-tof-S15. No modifica ningun archivo.
import csv, numpy as np
from scipy import stats
def cargar(B):
    out = []
    for t in csv.DictReader(open(B + "_tomas.csv", encoding="utf-8")):
        if t["valida"] != "1": continue
        r = [x for x in csv.DictReader(open(t["archivo"], encoding="utf-8")) if x["usada"] == "1"]
        ref = (float(t["ref_mm"]) + float(t["ref2_mm"] or t["ref_mm"])) / 2
        out.append((B[-6:], int(t["toma"]), ref, np.mean([float(x["dist2_mm"]) for x in r if x["dist2_mm"] and x["status2"] == "0"])))
    return out
A, N = cargar("tof1_20261124_124622"), cargar("tof1_20261124_150705")
a44, b44 = 1.0152, -11.71
print("Correccion de P-44 aplicada a las tomas nuevas:")
for s, k, ref, m in N:
    print(f"  toma {k}: ref {ref:.1f}  ToF2 {m:.1f}  corregido {(m-b44)/a44:.2f}  error {(m-b44)/a44-ref:+.2f} mm")
e = np.array([(m - b44) / a44 - ref for _, _, ref, m in N])
print(f"  error medio {e.mean():+.2f}, max |{np.abs(e).max():.2f}| mm")
T = A + N
ref = np.array([x[2] for x in T]); m = np.array([x[3] for x in T]); n = len(ref)
a, b = np.polyfit(ref, m, 1); res = m - (a * ref + b); sr = np.sqrt((res**2).sum() / (n - 2))
sxx = ((ref - ref.mean())**2).sum(); tc = stats.t.ppf(.975, n - 2)
ea = tc * sr / np.sqrt(sxx); eb = tc * sr * np.sqrt(1 / n + ref.mean()**2 / sxx)
ec = res / a
print(f"Recta combinada ({n} tomas, {ref.min():.1f}-{ref.max():.1f} mm): a = {a:.4f} +- {ea:.4f}, b = {b:.2f} +- {eb:.2f} mm, "
      f"std residual {sr:.2f} mm, error max tras corregir {np.abs(ec).max():.2f} mm")
c2 = np.polyfit(ref, m, 2)
print(f"  termino cuadratico {c2[0]:.2e} mm/mm^2 (curvatura en 260 mm de rango: {c2[0]*(130**2):+.2f} mm)")

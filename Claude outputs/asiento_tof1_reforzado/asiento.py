"""Asiento del ToF1 en la repisa de CajaPCB v3 snap4: reforzado y desplazado hacia afuera (+x).
- DX: desplazamiento del asiento (orejas + rebaje) hacia afuera de la caja.
- La cara inferior sigue en y = 9.5 (mismo plano de la placa del ToF); el refuerzo crece hacia arriba.
- Espesor 2 -> 4 mm en el asiento y en la union con la repisa; orejas con mas pared alrededor del agujero.
- El rebaje del conector se mantiene libre."""
import sys, cadquery as cq
DX = float(sys.argv[1]) if len(sys.argv)>1 else 5.0
VAR = sys.argv[2] if len(sys.argv)>2 else "B"
# B: refuerzo desde x=72 ; C: refuerzo hasta la pared + cartela
T_EXTRA = 2.0            # espesor extra hacia arriba (2 -> 4 mm)
import sys as _s
R_OREJA = 4.6            # radio exterior de las orejas (antes ~3.5)
D_AG = 3.6
if VAR=="D": T_EXTRA=4.0; R_OREJA=5.0      # D: asiento de 6 mm, orejas R5 y puentes a la repisa
caja=max(cq.importers.importStep("CajaPCB_v3_snap4.step").solids().vals(),key=lambda s:s.Volume())
Z0, Z1 = -133.5, -105.0
X0 = 82.5
REP = (9.5, 11.5)
reg = cq.Solid.makeBox(40, REP[1]-REP[0]+0.02, Z1-Z0, pnt=cq.Vector(X0, REP[0]-0.01, Z0))
asiento = caja.intersect(reg)                       # asiento original
resto = caja.cut(reg)                               # caja sin el asiento
mov = asiento.translate(cq.Vector(DX,0,0))
relleno = cq.Solid.makeBox(DX+0.5, REP[1]-REP[0], Z1-(-132.6), pnt=cq.Vector(X0-0.25, REP[0], -132.6))
nuevo = mov.fuse(relleno)
# orejas mas robustas
agujeros=[(92.1+DX,-109.3),(92.2+DX,-129.3)]
for x,z in agujeros:
    nuevo = nuevo.fuse(cq.Solid.makeCylinder(R_OREJA, REP[1]-REP[0], pnt=cq.Vector(x,REP[0],z), dir=cq.Vector(0,1,0)))
if VAR=="D":
    # puente bajo la oreja de -z: une la oreja con la repisa (antes quedaba en la punta de una tira)
    nuevo = nuevo.fuse(cq.Solid.makeBox(agujeros[1][0]-79.0, REP[1]-REP[0], 136.5-129.3, pnt=cq.Vector(79.0, REP[0], -136.5)))
    # puente sobre la oreja de +z: rellena el hueco entre la esquina de la repisa y la oreja
    nuevo = nuevo.fuse(cq.Solid.makeBox(agujeros[0][0]-85.0, REP[1]-REP[0], 109.3-105.0, pnt=cq.Vector(85.0, REP[0], -109.3)))
# losa de refuerzo encima: misma planta del asiento nuevo + franja de union sobre la repisa (x 72..X0)
XU = 72.0 if VAR=="B" else 65.0
union = cq.Solid.makeBox(X0-XU+0.5, REP[1]-REP[0], Z1-(-132.6), pnt=cq.Vector(XU, REP[0], -132.6))
if VAR=="D": union = cq.Solid.makeBox(X0-XU+0.5, REP[1]-REP[0], Z1-(-136.5), pnt=cq.Vector(XU, REP[0], -136.5))
planta = nuevo.fuse(union)
import math
losa = planta.translate(cq.Vector(0, REP[1]-REP[0], 0))
for k in range(2, math.ceil(T_EXTRA/2)+1):
    losa = losa.fuse(planta.translate(cq.Vector(0, k*(REP[1]-REP[0]), 0)))
losa = losa.intersect(cq.Solid.makeBox(200, T_EXTRA, 100, pnt=cq.Vector(0, REP[1], -160)))
nuevo = nuevo.fuse(losa)
# rebaje del conector libre (zona abierta entre orejas, desplazada) y agujeros
rebaje = cq.Solid.makeBox(40, 10, (-113.1)-(-125.5), pnt=cq.Vector(88.1+DX, 5, -125.5))
nuevo = nuevo.cut(rebaje)
for x,z in agujeros:
    nuevo = nuevo.cut(cq.Solid.makeCylinder(D_AG/2, 20, pnt=cq.Vector(x,0,z), dir=cq.Vector(0,1,0)))
if VAR in ("C","D"):
    # cartela triangular contra la pared de la caja (x~65.8), a lo ancho del asiento
    H_C, L_C = 7.0, 9.0
    tri = (cq.Workplane("XY").polyline([(65.0,REP[1]+T_EXTRA),(65.0,REP[1]+T_EXTRA+H_C),(65.8+L_C,REP[1]+T_EXTRA)]).close()
           .extrude(Z1-(-132.6 if VAR=='C' else -136.5)).translate((0,0,-132.6 if VAR=='C' else -136.5)).val())
    nuevo = nuevo.fuse(tri)
caja2 = resto.fuse(nuevo).clean()
print("vol caja", round(caja.Volume()), "->", round(caja2.Volume()))
bb=caja2.BoundingBox(); print(f"bbox x[{bb.xmin:.1f},{bb.xmax:.1f}]")
cq.exporters.export(cq.Workplane().add(caja2), f"CajaPCB_asiento_{VAR}_DX{DX:g}.step")
cq.exporters.export(cq.Workplane().add(caja2), f"CajaPCB_asiento_{VAR}_DX{DX:g}.stl")
# vistas
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig,ax=plt.subplots(1,2,figsize=(14,6))
def dr(a,s,pt,n,ix,iy,c,lw=1.2):
    sec=s.intersect(cq.Face.makePlane(600,600,basePnt=cq.Vector(*pt),dir=cq.Vector(*n)))
    for e in sec.Edges():
        P=[e.positionAt(t/30) for t in range(31)]; a.plot([getattr(p,ix) for p in P],[getattr(p,iy) for p in P],c,lw=lw)
dr(ax[0],caja,(0,10.5,0),(0,1,0),'x','z','#aaa',1); dr(ax[0],caja2,(0,10.5,0),(0,1,0),'x','z','C1')
ax[0].set_xlim(60,110); ax[0].set_ylim(-140,-95); ax[0].set_aspect('equal'); ax[0].grid(alpha=.3)
ax[0].set_title(f"Planta y=10.5: gris original, naranja nuevo (DX = {DX:g} mm)")
dr(ax[1],caja,(0,0,-109.3),(0,0,1),'x','y','#aaa',1); dr(ax[1],caja2,(0,0,-109.3),(0,0,1),'x','y','C1')
ax[1].set_xlim(55,110); ax[1].set_ylim(5,30); ax[1].set_aspect('equal'); ax[1].grid(alpha=.3)
ax[1].set_title(f"Corte z=-109.3 (por una oreja): espesor 2 -> {2+T_EXTRA:g} mm")
plt.tight_layout(); plt.savefig(f"vistas_asiento_{VAR}_DX{DX:g}.png",dpi=90)

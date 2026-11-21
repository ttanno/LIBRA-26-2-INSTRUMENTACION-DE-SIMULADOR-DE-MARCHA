"""Varilla de PLA Ø11 (antes Ø12) para el adaptador: holgura 0.8 mm por lado en los
agujeros originales Ø12.6 de la placa y de la base (antes 0.3 mm).
Ranuras para anillo de retención en las mismas alturas, al estándar de eje 11 mm
(DIN 471: ranura Ø10.5 × 1.1 mm). Incluye un anillo escalado al mismo eje por si los anillos son impresos."""
import cadquery as cq
SRC="/mnt/user-data/uploads/4d47d065-Adpatador_v2222.step"
sol=cq.importers.importStep(SRC).solids().vals()
D, D_RAN, L = 11.0, 10.5, 80.0
RANURAS=[(1.0,2.1),(52.4,53.5),(71.5,72.6)]
v=cq.Workplane("XZ").circle(D/2).extrude(-L)            # eje = +y, de y=0 a y=80
for y0,y1 in RANURAS:
    anillo=cq.Workplane("XZ").workplane(offset=-y0).circle(D/2+1).circle(D_RAN/2).extrude(-(y1-y0))
    v=v.cut(anillo)
v=v.val()
bb=v.BoundingBox(); print(f"varilla: Ø{bb.xmax-bb.xmin:.2f} y[{bb.ymin:.1f},{bb.ymax:.1f}] vol {v.Volume()/1000:.2f} cm3 (~{v.Volume()/1000*1.24:.0f} g PLA macizo)")
cq.exporters.export(cq.Workplane().add(v),"Varilla_D11.step"); cq.exporters.export(cq.Workplane().add(v),"Varilla_D11.stl")
# anillo original (en la varilla de x=40,z=50, y 71.6-72.6) escalado radialmente 10.5/11.5
ring=[s for s in sol if s.BoundingBox().ymin>71 and s.BoundingBox().xmin>30 and s.BoundingBox().zmin>38][0]
k=D_RAN/11.5
ring=ring.translate(cq.Vector(-40,-71.6,-50))
m=cq.Matrix([[k,0,0,0],[0,1,0,0],[0,0,k,0]])
ring2=ring.transformGeometry(m)
b=ring2.BoundingBox(); print(f"anillo escalado: {b.xmax-b.xmin:.2f} x {b.zmax-b.zmin:.2f} mm, espesor {b.ymax-b.ymin:.2f}")
cq.exporters.export(cq.Workplane().add(ring2),"Anillo_eje11_escalado.step"); cq.exporters.export(cq.Workplane().add(ring2),"Anillo_eje11_escalado.stl")
# chequeo en el ensamble: varillas nuevas en las 4 posiciones vs placa y base originales
placa=[s for s in sol if abs(s.Volume()-233880)<500][0]; base=[s for s in sol if abs(s.Volume()-374560)<500][0]
inter=0
for x,z in [(40,50),(-40,50),(-40,-50),(40,-50)]:
    vv=v.translate(cq.Vector(x,0,z)); inter+=vv.intersect(placa).Volume()+vv.intersect(base).Volume()
print("interferencia con placa/base originales:",round(inter,4))

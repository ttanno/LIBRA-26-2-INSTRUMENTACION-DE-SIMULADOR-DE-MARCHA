"""Mas holgura para las 4 varillas Ø12 del adaptador (Adpatador_v2222).
Original: agujeros Ø12.6 en la placa (y 55-70) y en la base (y 3.1-25) -> 0.3 mm por lado.
Nuevo: placa Ø13.6 (0.8 mm por lado), base Ø13.2 (0.6 mm por lado).
La base sigue guiando las varillas; la placa queda flotando sobre la celda."""
import cadquery as cq
SRC="/mnt/user-data/uploads/4d47d065-Adpatador_v2222.step"
sol=cq.importers.importStep(SRC).solids().vals()
POS=[(40,50),(-40,50),(-40,-50),(40,-50)]
D_PLACA, D_BASE = 13.6, 13.2
def agrandar(s, D):
    for (x,z) in POS:
        s=s.cut(cq.Solid.makeCylinder(D/2, 200, pnt=cq.Vector(x,-50,z), dir=cq.Vector(0,1,0)))
    return s.clean()
placa=[s for s in sol if abs(s.Volume()-233880)<500][0]
base =[s for s in sol if abs(s.Volume()-374560)<500][0]
placa2=agrandar(placa,D_PLACA); base2=agrandar(base,D_BASE)
print("placa", round(placa.Volume()), "->", round(placa2.Volume()), "| base", round(base.Volume()), "->", round(base2.Volume()))
# chequeo: holgura minima entre varillas y piezas nuevas
varillas=[s for s in sol if abs(s.Volume()-9020)<100]
print("interferencia varillas-placa:", round(sum(v.intersect(placa2).Volume() for v in varillas),4),
      " varillas-base:", round(sum(v.intersect(base2).Volume() for v in varillas),4))
for nombre,s in [("Placa_adaptador_holgura",placa2),("Base_guia_holgura",base2)]:
    cq.exporters.export(cq.Workplane().add(s), nombre+".step")
    cq.exporters.export(cq.Workplane().add(s), nombre+".stl")
asm=cq.Assembly()
for i,s in enumerate(sol):
    if s is placa: s=placa2
    elif s is base: s=base2
    asm.add(s, name=f"cuerpo_{i}")
asm.save("Adaptador_v2222_holgura_ensamble.step")

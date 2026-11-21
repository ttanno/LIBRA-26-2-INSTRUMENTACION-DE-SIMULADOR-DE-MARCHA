"""Soporte ToF2 v2 (reemplaza a C-37): asiento reforzado y mas separado.
Base de 3 mm bajo la repisa, 2x M3 en los agujeros libres (72.7,-86.2) y (72.7,-96.2).
Asiento = copia exacta del asiento del ToF1 (orejas + rebaje), cara inferior en y = 9.5
(mismo plano que el ToF1), trasladado DX/DZ.
Cambios frente a v1: asiento de 2 -> T_AS mm (crece hacia arriba), orejas R_OREJA,
nervios que unen el asiento con la escuadra, DX 11 -> 14 mm (mas espacio para la placa del ToF)."""
import sys, cadquery as cq
CAJA="CajaPCB_v3_snap4.step"
DX = float(sys.argv[1]) if len(sys.argv)>1 else 14.0
DZ = 28.3
V1 = len(sys.argv)>2 and sys.argv[2]=="v1"
caja=max(cq.importers.importStep(CAJA).solids().vals(),key=lambda s:s.Volume())
Y_PLANO=9.5; T_BASE=3.0 if V1 else 6.0; Y_TOP=14.5; HOLG=0.4; D_M3=3.4
T_AS = 2.0 if V1 else 5.0          # espesor del asiento
R_OREJA = 3.5 if V1 else 4.6
X_CARA=91.2; Z_BLOQ=(-104.0,-78.6)
recorte=cq.Solid.makeBox(96.5-82.5, 2.0, 133.0-105.6, pnt=cq.Vector(82.5,Y_PLANO,-133.0))
asiento=caja.intersect(recorte).translate(cq.Vector(DX,0,DZ))
# engrosar el asiento hacia arriba con su misma planta
if T_AS>2:
    for k in range(1,int(round(T_AS-2))+1):
        asiento=asiento.fuse(asiento.translate(cq.Vector(0,1.0,0)))
    asiento=asiento.intersect(cq.Solid.makeBox(200,T_AS,200,pnt=cq.Vector(0,Y_PLANO,-200)))
holes=[(92.1+DX,-109.3+DZ),(92.2+DX,-129.3+DZ)]
if not V1:
    for x,z in holes:
        asiento=asiento.fuse(cq.Solid.makeCylinder(R_OREJA,T_AS,pnt=cq.Vector(x,Y_PLANO,z),dir=cq.Vector(0,1,0)))
z0,z1=Z_BLOQ
xr0=X_CARA+HOLG; xr1=82.5+DX+1.5
base=cq.Solid.makeBox(xr1-66.0,T_BASE,z1-z0,pnt=cq.Vector(66.0,Y_PLANO-T_BASE,z0))
riser=cq.Solid.makeBox(xr1-xr0,Y_TOP-(Y_PLANO-T_BASE),z1-z0,pnt=cq.Vector(xr0,Y_PLANO-T_BASE,z0))
x_reb=87.4+DX
pieza=base.fuse(riser).fuse(asiento)
if V1:
    pieza=pieza.fuse(cq.Solid.makeBox(x_reb-1.0-xr0,Y_TOP-11.5,z1-z0,pnt=cq.Vector(xr0,11.5,z0)))
else:
    # losa sobre el asiento hasta el rebaje, a la altura de la escuadra, y nervios en los extremos z hasta las orejas
    pieza=pieza.fuse(cq.Solid.makeBox(x_reb-1.0-xr0,Y_TOP-Y_PLANO,z1-z0,pnt=cq.Vector(xr0,Y_PLANO,z0)))
    zs=[z for _,z in holes]
    for zc in (max(zs)+R_OREJA-3.0, min(zs)-R_OREJA):   # nervio de 3 mm a ras del borde exterior de cada oreja
        pieza=pieza.fuse(cq.Solid.makeBox(holes[0][0]-2.6-xr0,Y_TOP-Y_PLANO,3.0,pnt=cq.Vector(xr0,Y_PLANO,zc)))
    # rebaje del conector libre
    pieza=pieza.cut(cq.Solid.makeBox(40,20,(-113.1)-(-125.5),pnt=cq.Vector(88.1+DX,Y_PLANO-0.01,-125.5+DZ)))
for z in (-86.2,-96.2):
    pieza=pieza.cut(cq.Solid.makeCylinder(D_M3/2,20,pnt=cq.Vector(72.7,Y_PLANO-T_BASE-5,z),dir=cq.Vector(0,1,0)))
for x,z in holes:
    pieza=pieza.cut(cq.Solid.makeCylinder(3.6/2,30,pnt=cq.Vector(x,0,z),dir=cq.Vector(0,1,0)))
pieza=pieza.clean()
inter=pieza.intersect(caja).Volume(); bb=pieza.BoundingBox()
print("vol",round(pieza.Volume()),"interferencia caja",round(inter,3),f"bbox x[{bb.xmin:.1f},{bb.xmax:.1f}] y[{bb.ymin:.1f},{bb.ymax:.1f}] z[{bb.zmin:.1f},{bb.zmax:.1f}]")
print("agujeros ToF2:",holes)
tag="v1" if V1 else f"v2_DX{DX:g}"
cq.exporters.export(cq.Workplane().add(pieza),f"Soporte_ToF2_{tag}.step"); cq.exporters.export(cq.Workplane().add(pieza),f"Soporte_ToF2_{tag}.stl")

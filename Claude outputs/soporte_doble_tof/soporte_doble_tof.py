"""
Soporte vertical para los dos VL53L1X (ToF1 + ToF2) sobre la repisa de CajaPCB v3 snap4.
- Se fija con 4x M3 a los agujeros de la repisa: libres (72.7,-86.2), (72.7,-96.2)
  y orejas del antiguo asiento del ToF1 (92.1,-109.3), (92.2,-129.3).
- Lleva dos copias EXACTAS del asiento del ToF1 (orejas + rebaje del conector),
  giradas 90 deg para que los sensores miren hacia +x (afuera de la caja),
  lado a lado en horizontal (eje largo de cada placa en z), a la misma altura,
  con DZ_SEP mm entre centros.
- Atras de cada asiento queda abierto (sin pared trasera) para el conector y los tornillos.
Coordenadas = las del STEP de la caja (mm).
"""
import sys, cadquery as cq
CAJA = sys.argv[1] if len(sys.argv) > 1 else "CajaPCB_v3_snap4.step"
caja = max(cq.importers.importStep(CAJA).solids().vals(), key=lambda s: s.Volume())

Y_REP = 11.5          # cara superior de la repisa
T_BASE = 4.0
Y_B = Y_REP + T_BASE  # tope de la base
X_IN, X_OUT = 96.5, 98.5   # placa frontal (2 mm, como la repisa); cara del ToF en x = 98.5
Z0, Z1 = -133.0, -105.6    # extension en z del asiento original
DZ_SEP = 35.0              # distancia entre centros de los asientos (en z)
Y_S1 = Y_B + 2.0           # base del asiento inferior
H_S = 96.5 - 82.5          # alto del asiento girado (14 mm)
Y_TOP = Y_S1 + H_S + 2.0
T_RIB = 3.0
X_RIB0 = 84.0
D_M3 = 3.4

# asiento original (placa de 2 mm de la repisa con orejas y rebaje)
recorte = cq.Solid.makeBox(96.5 - 82.5, 2.0, Z1 - Z0, pnt=cq.Vector(82.5, 9.5, Z0))
asiento0 = caja.intersect(recorte)
# girar +90 deg en z: (x,y)->(-y,x); cara y=9.5 (lado del sensor) -> x = X_OUT
def colocar(dz):
    s = asiento0.rotate(cq.Vector(0,0,0), cq.Vector(0,0,1), 90)
    bb = s.BoundingBox()
    return s.translate(cq.Vector(X_OUT - bb.xmax, Y_S1 - bb.ymin, dz))
asientos = [colocar(0.0), colocar(DZ_SEP)]   # ToF1 en el lugar original en z, ToF2 desplazado DZ_SEP hacia +z
ZA, ZB = Z0, Z1 + DZ_SEP                     # extension total en z de los dos asientos

# placa frontal entre/alrededor de los asientos
frente = cq.Solid.makeBox(X_OUT - X_IN, Y_TOP - Y_B, ZB - ZA, pnt=cq.Vector(X_IN, Y_B, ZA))
for a in asientos:
    bb = a.BoundingBox()
    frente = frente.cut(cq.Solid.makeBox(X_OUT - X_IN + 1, bb.ymax - bb.ymin, bb.zmax - bb.zmin,
                                         pnt=cq.Vector(X_IN - 0.5, bb.ymin, bb.zmin)))
# base sobre la repisa, cubre los 4 agujeros
base = cq.Solid.makeBox(X_OUT - 67.5, T_BASE, (ZB + T_RIB) - (ZA - T_RIB), pnt=cq.Vector(67.5, Y_REP, ZA - T_RIB))
# costillas laterales (fuera del asiento en z) y travesano superior
rib1 = cq.Solid.makeBox(X_OUT - X_RIB0, Y_TOP - Y_REP, T_RIB, pnt=cq.Vector(X_RIB0, Y_REP, Z0 - T_RIB))
rib2 = cq.Solid.makeBox(X_OUT - X_RIB0, Y_TOP - Y_REP, T_RIB, pnt=cq.Vector(X_RIB0, Y_REP, ZB))
zm = (Z1 + Z0 + DZ_SEP) / 2                  # centro del espacio entre asientos
rib3 = cq.Solid.makeBox(X_OUT - X_RIB0, Y_TOP - Y_REP, T_RIB, pnt=cq.Vector(X_RIB0, Y_REP, zm - T_RIB/2))
top = cq.Solid.makeBox(X_OUT - X_RIB0, 3.0, ZB - ZA, pnt=cq.Vector(X_RIB0, Y_TOP - 3.0, ZA))

pieza = base
for p in [frente, rib1, rib2, rib3, top] + asientos:
    pieza = pieza.fuse(p)
pieza = pieza.clean()

# pase libre para tuercas/cabezas de los tornillos del ToF detras de cada oreja: nada que cortar (atras abierto)
# agujeros M3 en la base
for (x, z) in [(72.7, -86.2), (72.7, -96.2), (92.1, -109.3), (92.2, -129.3)]:
    pieza = pieza.cut(cq.Solid.makeCylinder(D_M3/2, 30, pnt=cq.Vector(x, Y_REP - 5, z), dir=cq.Vector(0,1,0)))

inter = pieza.intersect(caja).Volume()
bb = pieza.BoundingBox()
print("volumen mm3:", round(pieza.Volume(),1), "| interferencia con la caja:", round(inter,3))
print(f"bbox x[{bb.xmin:.1f},{bb.xmax:.1f}] y[{bb.ymin:.1f},{bb.ymax:.1f}] z[{bb.zmin:.1f},{bb.zmax:.1f}]")
for i,a in enumerate(asientos,1):
    b=a.BoundingBox(); print(f"asiento ToF{i}: y[{b.ymin:.1f},{b.ymax:.1f}] z[{b.zmin:.1f},{b.zmax:.1f}] cara x={b.xmax:.1f}")
# distancia libre entre tuerca M3 (6.4 entre vertices) en orejas de la base y la placa frontal
print("holgura tuerca oreja -> placa frontal:", round(X_IN - (92.2 + 3.2), 2), "mm")
cq.exporters.export(cq.Workplane().add(pieza), "Soporte_doble_ToF.step")
cq.exporters.export(cq.Workplane().add(pieza), "Soporte_doble_ToF.stl")
asm = cq.Assembly().add(caja, name="CajaPCB_v3_snap4", color=cq.Color(0.6,0.7,0.9)).add(pieza, name="Soporte_doble_ToF", color=cq.Color(0.95,0.6,0.2))
asm.save("Ensamble_caja_soporte_doble_ToF.step")

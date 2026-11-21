"""Varilla de PLA que reutiliza los seeger de eje 12 mm (DIN 471-12, ranura Ø11.5 x 1.1).
Ø12 solo en los tramos de las ranuras (y en la punta de arriba, para la perilla);
Ø11 donde pasa por los agujeros Ø12.6 de la base (y 3.1-25) y de la placa (y 55-70):
holgura 0.8 mm por lado al deslizar. Mismas alturas de ranura que la original.
Transiciones con chaflan de 0.5 mm para que no se enganche al entrar al agujero."""
import cadquery as cq
D, D_FINO, D_RAN, L = 12.0, 11.0, 11.5, 80.0
RAN=[(1.0,2.1),(52.4,53.5),(71.5,72.6)]
GRUESO=[(0.0,3.0),(51.5,54.0),(71.0,80.0)]     # tramos Ø12 (collares)
# perfil (r, y) para revolucionar
pts=[(0,0)]
def tramo(y0,y1,r): return [(r,y0),(r,y1)]
segs=[]
y=0.0
zonas=sorted([(a,b,D/2) for a,b in GRUESO]+[(3.0,51.5,D_FINO/2),(54.0,71.0,D_FINO/2)])
for a,b,r in zonas: segs+=tramo(a,b,r)
pts+= segs + [(0,L)]
v=cq.Workplane("XY").polyline(pts).close().revolve(360,(0,0,0),(0,1,0))
# chaflanes de transicion Ø12->Ø11 (0.5 mm a 45 grados): cono restado/sumado simple
for yc,sentido in [(3.0,+1),(51.5,-1),(54.0,+1),(71.0,-1)]:
    cono=cq.Solid.makeCone(D/2, D_FINO/2, 0.5, pnt=cq.Vector(0,yc if sentido>0 else yc,0), dir=cq.Vector(0,sentido,0))
    v=v.union(cq.Workplane().add(cono))
for y0,y1 in RAN:
    v=v.cut(cq.Workplane("XZ").workplane(offset=-y0).circle(D/2+1).circle(D_RAN/2).extrude(-(y1-y0)))
v=v.val()
for f in v.Faces():
    b=f.BoundingBox()
    if f.geomType() in("CYLINDER","CONE"): print(f.geomType(),f"D={b.xmax-b.xmin:.2f} y[{b.ymin:.2f},{b.ymax:.2f}]")
# chequeo contra placa y base originales, varilla en x=40,z=50, posiciones extremas +-1.5 mm
sol=cq.importers.importStep("/mnt/user-data/uploads/4d47d065-Adpatador_v2222.step").solids().vals()
placa=[s for s in sol if abs(s.Volume()-233880)<500][0]; base=[s for s in sol if abs(s.Volume()-374560)<500][0]
for dy in (-1.5,0,1.1):
    vv=v.translate(cq.Vector(40,dy,50))
    print(f"desplazada {dy:+.1f} mm: interferencia placa {vv.intersect(placa).Volume():.3f}  base {vv.intersect(base).Volume():.3f} mm3")
cq.exporters.export(cq.Workplane().add(v),"Varilla_D11_seeger12.step"); cq.exporters.export(cq.Workplane().add(v),"Varilla_D11_seeger12.stl")

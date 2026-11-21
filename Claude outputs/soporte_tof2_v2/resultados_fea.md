# Soporte del ToF2: v1 (C-37) frente a v2 reforzado

FEM lineal elástico (gmsh + scikit-fem + pyamg, tetraedros cuadráticos de ~1 mm), PLA E = 3500 MPa, ν = 0.35.
Base empotrada en la zona de los tornillos (x < 80). 10 N por oreja (20 N en total).

| Carga | v1: σ_VM máx. | v1: flecha | v2: σ_VM máx. | v2: flecha |
|---|---|---|---|---|
| Jalar el sensor hacia abajo (−y) | 14.5 MPa (unión asiento–escuadra) | 0.53 mm | **4.7 MPa** | **0.10 mm** |
| Hacia afuera (x) | 2.5 MPa | 0.06 mm | 2.3 MPa | 0.02 mm |
| Lateral (z) | 6.6 MPa | 0.05 mm | 3.3 MPa | 0.02 mm |

Cambios de v2: asiento de 2 → 5 mm (crece hacia arriba; la cara de apoyo del ToF sigue en y = 9.5, mismo plano que el ToF1), orejas de radio 3.5 → 4.6 mm, losa y nervios que unen el asiento con la escuadra, base de 3 → 6 mm, y asiento 3 mm más afuera (DX 11 → 14) para dar espacio a la placa del ToF. Tornillos de la base: M3×12 (6 mm de base + 2 mm de repisa).
Un intento intermedio con la base de 3 mm daba 17.9 MPa en la base, por eso se engrosó.

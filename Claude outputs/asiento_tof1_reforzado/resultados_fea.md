# Simulación del asiento del ToF1 (FEM lineal elástico)

- Submodelo de la caja: x 60–108, y 9–32, z −137…−101 mm; empotrado en x = 60 (dentro del cuerpo de la caja). El borde en z = −101 queda libre (conservador).
- Malla de tetraedros cuadráticos (gmsh, tamaño 1.2 mm) y solución con scikit-fem + pyamg. PLA: E = 3500 MPa, ν = 0.35.
- Cargas por oreja (10 N cada una, 20 N en total):
  - **vertical**: el tornillo jala el asiento hacia abajo (−y), aplicado en la corona bajo la cabeza;
  - **x**: empuje hacia afuera sobre el agujero;
  - **z**: empuje lateral sobre el agujero.
- σ_VM máx. excluye 3.6 mm alrededor de cada agujero (singularidad de la carga aplicada); en los tres casos el máximo total coincidió con el de fuera de las orejas o fue menor.

| Variante | Vertical: σ_VM máx. | Dónde | Flecha máx. | x: σ_VM | z: σ_VM |
|---|---|---|---|---|---|
| A · snap4 original (2 mm) | 36.2 MPa | raíz contra la pared (x = 65.7) | 1.89 mm | 2.2 MPa | 6.7 MPa |
| B · desplazado 5 mm, 4 mm desde x = 72 | **52.2 MPa** | raíz contra la pared (x = 65.7) | 1.89 mm | 2.0 MPa | 3.7 MPa |
| C · desplazado 5 mm, 4 mm hasta la pared + cartela 7×9 mm | 8.1 MPa | esquina inferior del asiento (x 82.7, z −132.5) | 0.28 mm | 1.2 MPa | 3.7 MPa |
| **D · como C, asiento de 6 mm, orejas R5 y puentes que unen cada oreja con la repisa** | **3.1 MPa** | arranque de la cartela (x 75) | **0.09 mm** | 0.8 MPa | 1.8 MPa |

Conclusión: la rotura está en la raíz del voladizo contra la pared (coincide con la zona marcada). La variante B empeoraba ese punto (brazo 5 mm más largo y escalón de espesor). La C baja el esfuerzo máximo ~4.5× respecto del original y ~6× respecto de B, y la flecha ~7×. Con 20 N, factor de seguridad ≈ 3 frente a ~25 MPa entre capas de PLA.

Versión entregada: **D** (`CajaPCB_v3_snap5_asiento_6mm_DX5`). Frente al original: esfuerzo máximo ~12 veces menor y flecha ~20 veces menor; factor de seguridad ≈ 8 con 20 N.

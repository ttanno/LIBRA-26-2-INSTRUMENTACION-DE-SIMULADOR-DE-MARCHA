@echo off
REM S15 - Celda con varillas D11 + anillos: roce (repeticion de P-33), recalibracion y masas conocidas
REM Requisitos: ESP32 con test_hx711.ino, visor y monitor serie CERRADOS, galleta encendida >= 5 min.
REM Cambia aqui el puerto, la fecha de la sesion y las masas medidas en la balanza:
set PUERTO=COM7
set S=fuerza_20261124
REM kg: adaptador + 4 varillas D11 (PLA) + anillos = 200 g (balanza, 24/11); el 409 g de P-32 es dudoso
set MADAP=0.200
REM kg: MASA B = segunda masa conocida que se APOYA sobre la placa (pesarla hoy) y pesa (P-28)
set MPYLON=1.000
set MPESA=2.246
cd /d "%~dp0"

echo.
echo === PASO 0: encabezado de arranque (reinicia el ESP32, guarda tara y factor actuales)
pause
py registrar_celda.py config --port %PUERTO% --sesion %S%

echo.
echo ================= A. ROCE DEL ADAPTADOR (repeticion de P-33) =================
echo === PASO 1: asentamiento (60 s) + tara (22 s). Adaptador PUESTO, sin pesa, no toques nada.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre p1_asentamiento_tara --fases "asent|ADAPTADOR PUESTO/no toques nada|60; tara|TARA/no toques nada|22|t"

echo.
echo === PASO 2: levantar / poner el adaptador, 3 ciclos (100 s). Sigue la ventana.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre p2_adaptador --fases "ref0|ADAPTADOR PUESTO/no toques|10; sinA1|LEVANTA EL ADAPTADOR/ciclo 1 de 3|15; conA1|PON EL ADAPTADOR/ciclo 1 de 3|15; sinA2|LEVANTA EL ADAPTADOR/ciclo 2 de 3|15; conA2|PON EL ADAPTADOR/ciclo 2 de 3|15; sinA3|LEVANTA EL ADAPTADOR/ciclo 3 de 3|15; conA3|PON EL ADAPTADOR/y dejalo puesto|15"

echo.
echo === PASO 3: pesa de 2246 g puesta / quitada, 3 ciclos (100 s). Pesa CENTRADA.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre p3_pesa --fases "ref0|SIN PESA/no toques|10; conP1|PON LA PESA (centrada)/ciclo 1 de 3|15; sinP1|QUITA LA PESA/ciclo 1 de 3|15; conP2|PON LA PESA (centrada)/ciclo 2 de 3|15; sinP2|QUITA LA PESA/ciclo 2 de 3|15; conP3|PON LA PESA (centrada)/ciclo 3 de 3|15; sinP3|QUITA LA PESA/y dejala fuera|15"

echo.
echo === PASO 4: deriva, 62 s sin tocar nada (adaptador puesto, sin pesa).
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre p4_deriva --fases "deriva|NO TOQUES NADA/deriva 60 s|62"

echo.
echo === ANALISIS DEL ROCE
py analizar_friccion.py --sesion %S% --masa-adaptador %MADAP%
echo.
echo Si el veredicto es (a) SIN ROCE, sigue con la recalibracion.
echo Si es (b) o (c), cierra esta ventana (Ctrl+C) y revisa el montaje antes de seguir.
pause

echo.
echo ================= B. RECALIBRACION CON EL ADAPTADOR MONTADO =================
echo === PASO 5a: tara en vacio. Adaptador PUESTO, SIN pesa.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre c1_tara --fases "asent|ADAPTADOR PUESTO, SIN PESA/no toques|20; tara|TARA/no toques nada|22|t"

echo.
echo === PASO 5b: pon la pesa de 2246 g CENTRADA y suelta. Luego presiona una tecla.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre c2_factor --fases "asent|PESA PUESTA/no toques|8; k|CALCULANDO FACTOR/no toques|17|k%MPESA%"
echo.
echo === Quita la pesa. (El factor nuevo queda guardado en la flash del ESP32.)
pause

echo.
echo ================= C. VERIFICACION CON MASAS CONOCIDAS =================
echo Masa B = %MPYLON% kg, pesa = %MPESA% kg. Pon cada carga CENTRADA sobre la placa y suelta.
echo En PW van la pesa y la masa B juntas: una encima de la otra o lado a lado, simetricas respecto al centro.
echo === PASO 6: 2 vueltas de 6 cargas (unos 3 min). Sigue la ventana.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre m_masas --fases "ref0|SIN CARGA/no toques|12; P1|PON LA MASA B/vuelta 1 de 2|15; PW1|AGREGA LA PESA (junto a la masa B)|15; Pd1|QUITA LA PESA/deja la masa B|15; Z1|QUITA LA MASA B/sin carga|15; W1|PON SOLO LA PESA|15; Z2|QUITA LA PESA/sin carga|15; P2|PON LA MASA B/vuelta 2 de 2|15; PW2|AGREGA LA PESA (junto a la masa B)|15; Pd2|QUITA LA PESA/deja la masa B|15; Z3|QUITA LA MASA B/sin carga|15; W2|PON SOLO LA PESA|15; Z4|QUITA LA PESA/y deja todo sin carga|15"

echo.
echo === ANALISIS DE LAS MASAS
py analizar_masas.py --sesion %S% --masa-pylon %MPYLON% --masa-pesa %MPESA%
echo.
echo Listo. Resumenes: resumen_%S%.md y resumen_%S%_masas.md (graficas en Evidencias\graficos-S15).
pause

@echo off
REM S15 - Solo el paso 6 (masas conocidas) de correr_fuerza_1, con MASA B en vez del pylon
REM Requisitos: ESP32 con test_hx711.ino, visor y monitor serie CERRADOS, galleta encendida >= 5 min.
REM Cambia aqui el puerto, la fecha de la sesion y las masas medidas en la balanza:
set PUERTO=COM7
set S=fuerza_20261124b
REM kg: adaptador + 4 varillas D11 (PLA) + anillos = 200 g (balanza, 24/11); el 409 g de P-32 es dudoso
set MADAP=0.200
REM kg: MASA B = bloque de metal, 4579 g (balanza SF-400, 24/11), se APOYA sobre la placa; pesa 2246 g (misma balanza, P-28)
set MPYLON=4.579
set MPESA=2.246
cd /d "%~dp0"
cd /d "%~dp0"
echo ================= C. VERIFICACION CON MASAS CONOCIDAS =================
echo Masa B = %MPYLON% kg, pesa = %MPESA% kg. Pon cada carga CENTRADA sobre la placa y suelta.
echo En PW van la pesa y la masa B juntas: una encima de la otra o lado a lado, simetricas respecto al centro.
echo === PASO 6: 2 vueltas de 6 cargas (unos 4 min, con avisos de 5 s). Sigue la ventana.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre m_masas --fases "ref0|SIN CARGA/no toques|12; avP1|PREPARATE/en 5 s: PON LA MASA B|5; P1|PON LA MASA B/vuelta 1 de 2|15; avPW1|PREPARATE/en 5 s: AGREGA LA PESA (junto a la masa B)|5; PW1|AGREGA LA PESA (junto a la masa B)|15; avPd1|PREPARATE/en 5 s: QUITA LA PESA|5; Pd1|QUITA LA PESA/deja la masa B|15; avZ1|PREPARATE/en 5 s: QUITA LA MASA B|5; Z1|QUITA LA MASA B/sin carga|15; avW1|PREPARATE/en 5 s: PON SOLO LA PESA|5; W1|PON SOLO LA PESA|15; avZ2|PREPARATE/en 5 s: QUITA LA PESA|5; Z2|QUITA LA PESA/sin carga|15; avP2|PREPARATE/en 5 s: PON LA MASA B|5; P2|PON LA MASA B/vuelta 2 de 2|15; avPW2|PREPARATE/en 5 s: AGREGA LA PESA (junto a la masa B)|5; PW2|AGREGA LA PESA (junto a la masa B)|15; avPd2|PREPARATE/en 5 s: QUITA LA PESA|5; Pd2|QUITA LA PESA/deja la masa B|15; avZ3|PREPARATE/en 5 s: QUITA LA MASA B|5; Z3|QUITA LA MASA B/sin carga|15; avW2|PREPARATE/en 5 s: PON SOLO LA PESA|5; W2|PON SOLO LA PESA|15; avZ4|PREPARATE/en 5 s: QUITA LA PESA|5; Z4|QUITA LA PESA/y deja todo sin carga|15"

echo.
echo === ANALISIS DE LAS MASAS
py analizar_masas.py --sesion %S% --masa-pylon %MPYLON% --masa-pesa %MPESA%
echo.
echo Listo. Resumenes: resumen_%S%.md y resumen_%S%_masas.md (graficas en Evidencias\graficos-S15).
pause

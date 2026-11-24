@echo off
REM S15 - Celda vs AMTI en escalones de carga y descarga (hasta ~550 N), 2 repeticiones
REM Requisitos: ESP32 con test_hx711.ino (ya recalibrado con correr_fuerza_1), visor y monitor serie CERRADOS.
set PUERTO=COM7
set S=fuerza_20261124
cd /d "%~dp0"

echo.
echo Antes de cada repeticion:
echo  1. Montaje completo (base + celda + adaptador D11 + pylon) CENTRADO sobre la AMTI.
echo     Cable de la celda fijo, sin colgar fuera de la plataforma (P-32: hasta ~1 N).
echo  2. En el software de la AMTI: cero (zero) CON TODO EL MONTAJE PUESTO.
echo  3. Trial de 300 s a 1000 Hz. Arranca el trial y LUEGO presiona una tecla aqui.
echo  4. La carga va centrada y vertical sobre el pylon. Mira la Fz en vivo de la AMTI
echo     para llegar a cada nivel y mantenla QUIETA hasta que cambie la ventana.
echo  5. Al terminar: deten el trial y EXPORTALO A .TXT (N). Copia el .txt y el .bsf a esta carpeta.
echo.

set FASES=cero^|NO TOQUES NADA/tara de la celda^|14^|t; g1^|GOLPE CORTO/sobre el pylon^|4; base^|NO TOQUES^|8; c1^|SUBE A ~50 N/escalon 1 de 11^|10; c2^|SUBE A ~100 N/escalon 2 de 11^|10; c3^|SUBE A ~150 N/escalon 3 de 11^|10; c4^|SUBE A ~200 N/escalon 4 de 11^|10; c5^|SUBE A ~250 N/escalon 5 de 11^|10; c6^|SUBE A ~300 N/escalon 6 de 11^|10; c7^|SUBE A ~350 N/escalon 7 de 11^|10; c8^|SUBE A ~400 N/escalon 8 de 11^|10; c9^|SUBE A ~450 N/escalon 9 de 11^|10; c10^|SUBE A ~500 N/escalon 10 de 11^|10; c11^|SUBE A ~550 N/maximo^|10; d1^|BAJA A ~500 N/descarga 1 de 10^|10; d2^|BAJA A ~450 N/descarga 2 de 10^|10; d3^|BAJA A ~400 N/descarga 3 de 10^|10; d4^|BAJA A ~350 N/descarga 4 de 10^|10; d5^|BAJA A ~300 N/descarga 5 de 10^|10; d6^|BAJA A ~250 N/descarga 6 de 10^|10; d7^|BAJA A ~200 N/descarga 7 de 10^|10; d8^|BAJA A ~150 N/descarga 8 de 10^|10; d9^|BAJA A ~100 N/descarga 9 de 10^|10; d10^|BAJA A ~50 N/descarga 10 de 10^|10; fin0^|QUITA TODA LA CARGA/no toques^|12; g2^|GOLPE CORTO/sobre el pylon^|4; fin^|NO TOQUES^|6

echo === REPETICION 1: arranca el trial de la AMTI y presiona una tecla.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre e1_escalones --fases "%FASES%"
echo.
echo Deten el trial de la AMTI y exportalo a .txt. Anota su numero (Trial000xx).
echo.
echo === REPETICION 2: vuelve a hacer cero en la AMTI con todo puesto, arranca otro trial y presiona una tecla.
pause
py registrar_celda.py ciclos --port %PUERTO% --sesion %S% --nombre e2_escalones --fases "%FASES%"
echo.
echo Deten el trial y exportalo a .txt. Para analizar (cambia los numeros de los trials):
echo   py analizar_escalones.py --sesion %S% --nombre e1_escalones --amti Trial000xx.txt
echo   py analizar_escalones.py --sesion %S% --nombre e2_escalones --amti Trial000yy.txt
pause

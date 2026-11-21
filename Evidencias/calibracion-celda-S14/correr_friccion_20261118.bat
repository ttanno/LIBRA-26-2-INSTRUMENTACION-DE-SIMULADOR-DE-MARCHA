@echo off
REM Repeticion de P-33 (roce del adaptador) despues de corregir las varillas - 18/11
REM Requisitos: ESP32 con test_hx711.ino, puerto COM7, visor y monitor serie CERRADOS.
REM Si tu puerto no es COM7, cambialo aqui:
set PUERTO=COM7
set S=friccion_20261118
cd /d "%~dp0"

echo.
echo === PASO 1: asentamiento (60 s) + tara (22 s). Adaptador PUESTO, no toques nada.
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
echo === ANALISIS
py analizar_friccion.py --sesion %S%
echo.
echo Listo. Resultado en resumen_friccion.md (y grafica en Evidencias\graficos-S14).
pause

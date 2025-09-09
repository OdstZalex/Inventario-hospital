@echo off
:: Ir a la carpeta del script (ajusta la ruta si es diferente)
cd /d %~dp0

:: Abrir el visualizador en navegador por defecto y cerrar CMD
start "" streamlit run Navegador.py
exit

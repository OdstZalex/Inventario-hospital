@echo off
echo ==============================================
echo 🚀 Instalador de dependencias - Visualizador de Inventario
echo ==============================================
echo.

:: Usar el mismo Python que tengas en PATH
python -m pip install --upgrade pip

echo.
echo 🔹 Instalando librerías necesarias...
python -m pip install streamlit pandas openpyxl streamlit-autorefresh

echo.
echo ✅ Instalación completada.
echo 👉 Ahora puedes ejecutar: streamlit run Navegador.py
echo.
pause

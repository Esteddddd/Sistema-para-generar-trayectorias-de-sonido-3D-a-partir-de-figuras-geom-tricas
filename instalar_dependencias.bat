@echo off
echo ============================================================
echo Instalando dependencias para el sistema de prediccion
echo ============================================================
echo.

echo Instalando mysql-connector-python...
pip install mysql-connector-python

echo.
echo Instalando pandas y openpyxl...
pip install pandas openpyxl

echo.
echo ============================================================
echo Verificando instalacion...
echo ============================================================
python -c "import mysql.connector; print('✅ MySQL connector instalado')"
python -c "import pandas; print('✅ Pandas instalado')"
python -c "import openpyxl; print('✅ OpenPyXL instalado')"

echo.
echo ============================================================
echo Instalacion completada!
echo ============================================================
echo.
echo Ahora puedes ejecutar:
echo   python app.py
echo.
pause

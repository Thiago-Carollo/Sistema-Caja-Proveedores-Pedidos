@echo off
title Iniciando Sistema de Caja...
cd /d "%~dp0"

echo ===================================================
echo Verificando e instalando dependencias del sistema...
echo ===================================================
python -m pip install -r requirements.txt -q

start "" pythonw app.py
exit
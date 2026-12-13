@echo off
title Iniciando Sistema de Pedidos a Proveedores...
cd /d "%~dp0"

echo ===================================================
echo Verificando dependencias del sistema...
echo ===================================================
python -m pip install -r requirements.txt -q

start pythonw main.py
exit

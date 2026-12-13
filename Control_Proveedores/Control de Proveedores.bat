@echo off
title Iniciando Sistema de Proveedores...
cd /d "%~dp0"

echo ===================================================
echo Verificando e instalando dependencias del sistema...
echo ===================================================
python -m pip install -r requirements.txt -q

if not exist "%USERPROFILE%\Desktop\Control Proveedores.lnk" (
    powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('$HOME\Desktop\Control Proveedores.lnk'); $Shortcut.TargetPath = '%~dp0Control de Proveedores.bat'; $Shortcut.WorkingDirectory = '%~dp0'; $Shortcut.IconLocation = '%~dp0icono.ico'; $Shortcut.Save()"
)

if not exist "Control Proveedores - Acceso Directo.lnk" (
    powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%~dp0Control Proveedores - Acceso Directo.lnk'); $Shortcut.TargetPath = '%~dp0Control de Proveedores.bat'; $Shortcut.WorkingDirectory = '%~dp0'; $Shortcut.IconLocation = '%~dp0icono.ico'; $Shortcut.Save()"
)

start pythonw app.py
exit
@echo off
title Suite Comercial - Iniciador
cd /d "%~dp0"

set "PY_CMD=python"
where python >nul 2>&1
if errorlevel 1 (
    where py >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] No se encontro Python instalado en el sistema.
        echo Instala Python 3.10 o superior y marca "Add Python to PATH".
        pause
        exit /b 1
    )
    set "PY_CMD=py -3"
)

echo =========================================================
echo Verificando e instalando dependencias de ambos programas
echo =========================================================
%PY_CMD% -m pip install -r requirements.txt -q
if errorlevel 1 (
    echo [AVISO] Hubo un problema al verificar dependencias. Intentando iniciar igual...
    timeout /t 3 >nul
)

if /i "%PY_CMD%"=="python" (
    where pythonw >nul 2>&1 && (
        start "" pythonw iniciador.py
        exit /b 0
    )
) else (
    where pyw >nul 2>&1 && (
        start "" pyw -3 iniciador.py
        exit /b 0
    )
)

start "" %PY_CMD% iniciador.py
exit /b 0

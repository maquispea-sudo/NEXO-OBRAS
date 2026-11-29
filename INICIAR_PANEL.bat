@echo off
rem ============================================================================
rem  NEXO OBRA (NO) / BIMbo - doble clic para iniciar el panel completo
rem  1. Crea el entorno .venv la primera vez e instala nexo-ia\requirements.txt
rem  2. Lee la configuracion opcional de .env (IA: NEXO_LLM, OPENAI_API_KEY, ...)
rem  3. Usa el puerto 8770; si lo ocupa el complemento de Revit, usa el 8771
rem  4. Abre el navegador y deja el servidor corriendo (cerrar esta ventana = apagarlo)
rem  Las claves van SOLO en .env (no se sube a GitHub). Ver .env.ejemplo
rem ============================================================================
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title NEXO OBRA - panel

where py >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No se encontro Python. Instala Python 3.10 o superior desde python.org
    echo         y marca "Add python.exe to PATH" durante la instalacion.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Primera vez: creando el entorno .venv ...
    py -3 -m venv .venv || goto :fallo
    echo Instalando dependencias, puede tardar unos minutos ...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r nexo-ia\requirements.txt || goto :fallo
)

if exist ".env" (
    echo Leyendo configuracion de .env
    for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
        if not "%%B"=="" set "%%A=%%B"
    )
)

if "%NEXO_PUERTO%"=="" (
    set "NEXO_PUERTO=8770"
    netstat -ano | findstr /r /c:":8770 .*LISTENING" >nul && set "NEXO_PUERTO=8771"
)
if "%NEXO_LLM%"=="" set "NEXO_LLM=plantilla"

echo.
echo  Panel:   http://127.0.0.1:%NEXO_PUERTO%/
echo  IA:      %NEXO_LLM%   (plantilla = sin IA; configura .env para usar OpenAI u otro)
echo  Para apagar el panel, cierra esta ventana.
echo.
start "" cmd /c "timeout /t 4 >nul & start "" http://127.0.0.1:%NEXO_PUERTO%/"
".venv\Scripts\python.exe" -m nexo.bootstrap
echo.
echo El servidor se detuvo.
pause
exit /b 0

:fallo
echo.
echo [ERROR] No se pudo preparar el entorno. Revisa el mensaje de arriba.
pause
exit /b 1

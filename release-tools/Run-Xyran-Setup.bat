@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

title Xyran AI - Minecraft Community Edition
echo ============================================
echo   Xyran AI - Minecraft Community Edition
echo ============================================
echo.

set "PY_EXE="
call :find_python

if not defined PY_EXE (
    echo Python 3.10+ was not found on this PC.
    echo Attempting official Python 3.12 installation...
    where winget >nul 2>&1
    if !errorlevel! equ 0 (
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        call :find_python
    )
)

if not defined PY_EXE (
    echo Downloading official Python Software Foundation installer...
    set "PY_ARCH=amd64"
    if /I "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "PY_ARCH=arm64"
    set "XYRAN_PY_URL=https://www.python.org/ftp/python/3.12.10/python-3.12.10-!PY_ARCH!.exe"
    set "XYRAN_PY_INST=%TEMP%\python-3.12.10-!PY_ARCH!.exe"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; $ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri $env:XYRAN_PY_URL -OutFile $env:XYRAN_PY_INST; $sig=Get-AuthenticodeSignature $env:XYRAN_PY_INST; if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') { throw 'Invalid Python Software Foundation digital signature.' }"
    if errorlevel 1 (
        echo.
        echo ERROR: Could not download or verify official Python 3.12.
        echo Please install Python 3.12 manually from https://www.python.org/downloads/windows/
        pause
        exit /b 1
    )
    "!XYRAN_PY_INST!" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_tcltk=1
    del /f /q "!XYRAN_PY_INST!" >nul 2>&1
    call :find_python
)

if not defined PY_EXE (
    echo.
    echo ERROR: Python 3.10+ could not be located after installation.
    echo Close this window, reopen it, or install Python 3.12 from python.org.
    pause
    exit /b 1
)

set "VENV_DIR=%LOCALAPPDATA%\xyran\venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "VENV_PYW=%VENV_DIR%\Scripts\pythonw.exe"

if not exist "%VENV_PY%" (
    echo Setting up isolated Xyran Python environment...
    if "%PY_EXE%"=="py -3" (
        py -3 -m venv "%VENV_DIR%"
    ) else (
        "%PY_EXE%" -m venv "%VENV_DIR%"
    )
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment in %VENV_DIR%.
        pause
        exit /b 1
    )
)

"%VENV_PY%" -c "import tkinter, yaml, cryptography" >nul 2>&1
if errorlevel 1 (
    echo Installing required Python packages ^(PyYAML, cryptography^)...
    "%VENV_PY%" -m pip install --disable-pip-version-check --quiet pyyaml==6.0.2 cryptography==44.0.0
    if errorlevel 1 (
        echo ERROR: Failed installing Python dependencies. Check internet connection and retry.
        pause
        exit /b 1
    )
)

"%VENV_PY%" -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo ERROR: This Python installation does not include Tkinter ^(tcl/tk^).
    echo Reinstall Python 3.12 from python.org with "tcl/tk and IDLE" enabled.
    pause
    exit /b 1
)

echo Launching Xyran AI...
if exist "%VENV_PYW%" (
    start "" "%VENV_PYW%" "%~dp0installer\app.py"
) else (
    start "" "%VENV_PY%" "%~dp0installer\app.py"
)
exit /b 0

:find_python
for %%C in ("%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" "%ProgramFiles%\Python313\python.exe" "%ProgramFiles%\Python312\python.exe") do (
    if exist "%%~C" (
        "%%~C" -c "import sys, tkinter; assert sys.version_info >= (3, 10)" >nul 2>&1
        if !errorlevel! equ 0 (
            set "PY_EXE=%%~C"
            goto :eof
        )
    )
)
where py >nul 2>&1
if !errorlevel! equ 0 (
    py -3 -c "import sys, tkinter; assert sys.version_info >= (3, 10)" >nul 2>&1
    if !errorlevel! equ 0 (
        set "PY_EXE=py -3"
        goto :eof
    )
)
where python >nul 2>&1
if !errorlevel! equ 0 (
    python -c "import sys, tkinter; assert sys.version_info >= (3, 10) and 'WindowsApps' not in sys.executable" >nul 2>&1
    if !errorlevel! equ 0 (
        set "PY_EXE=python"
        goto :eof
    )
)
goto :eof

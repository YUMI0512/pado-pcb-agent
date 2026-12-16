@echo off
setlocal
title Pado AI
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
where.exe /q codex.exe
if errorlevel 1 (
    for /f "usebackq delims=" %%D in (`powershell.exe -NoProfile -NonInteractive -Command "(Get-AppxPackage OpenAI.Codex).InstallLocation"`) do if exist "%%D\app\resources\codex.exe" set "PATH=%%D\app\resources;%PATH%"
)
python -B -X utf8 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
    python -B -X utf8 outputs\pado_bridge.py
) else (
    py -3.11 -B -X utf8 -c "import sys" >nul 2>&1
    if errorlevel 1 (
        echo Pado requires Python 3.11 or newer. https://www.python.org/downloads/
        pause
        exit /b 1
    )
    py -3.11 -B -X utf8 outputs\pado_bridge.py
)
if errorlevel 1 (
    pause
    exit /b 1
)
popd

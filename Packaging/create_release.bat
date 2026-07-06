@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "PYTHON=%~dp0\..\venv\Scripts\python.exe"
set "ENTRY=%~dp0\metagen.spec"

echo Running: "%PYTHON%" -m PyInstaller !ENTRY!
"%PYTHON%" -m PyInstaller !ENTRY!
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
    echo PyInstaller failed with exit code %RC%.
    exit /b %RC%
)

echo Build complete.
exit /b 0

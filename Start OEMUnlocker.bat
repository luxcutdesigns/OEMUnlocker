@echo off
rem OEMUnlocker by Realslow.7 (Instagram @realslow.7) - Windows starter. 7.wolslaeR
rem Finds Python 3.10+ (py launcher first), makes .venv next to this file, installs requirements.txt, starts the app.
rem Options: --console (show messages), --setup-only (only make .venv and install the packages).
setlocal EnableExtensions
cd /d "%~dp0"
title OEMUnlocker
set "VENV=%~dp0.venv"
set "VPY=%VENV%\Scripts\python.exe"

if exist "%VPY%" goto :have_venv

echo OEMUnlocker: first start, setting up (needs internet once for the Python packages)...
set "PY="
rem prefer the versions that have every package as a ready wheel, then any Python 3.10+
for %%V in (3.11 3.13 3.12 3.10 3) do (
  if not defined PY (
    py -%%V -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) and sys.maxsize > 2**32 else 1)" >nul 2>nul && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) and sys.maxsize > 2**32 else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo.
  echo  Python 3.10 or newer ^(64-bit^) was not found.
  echo  Install it from https://www.python.org/downloads/windows/
  echo  ^(during setup tick "Add python.exe to PATH" and keep "py launcher" ticked^), then start this file again.
  echo.
  pause
  exit /b 1
)
echo Using %PY%
%PY% -m venv "%VENV%"
if errorlevel 1 (
  echo Could not create the virtual environment in "%VENV%".
  pause
  exit /b 1
)

:have_venv
rem (re)install the packages when requirements.txt changed since the last install
fc /b "requirements.txt" "%VENV%\requirements.installed" >nul 2>nul
if not errorlevel 1 goto :check
echo Installing Python packages (requirements.txt)...
"%VPY%" -m pip install --disable-pip-version-check --upgrade pip >nul 2>nul
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo.
  echo  Installing the Python packages failed. Check your internet connection and start this file again.
  echo  If it keeps failing, delete the ".venv" folder next to this file and try again.
  pause
  exit /b 1
)
copy /y "requirements.txt" "%VENV%\requirements.installed" >nul

:check
"%VPY%" -c "import PIL, numpy, dissect.qnxfs" >nul 2>nul
if errorlevel 1 (
  echo  A Python package is missing. Delete the ".venv" folder next to this file and start this file again.
  pause
  exit /b 1
)

if "%~1"=="--setup-only" (
  echo Setup OK: "%VPY%"
  exit /b 0
)

rem the app: local server on http://localhost:8777/ + an Edge/Chrome app window (no console window)
if "%~1"=="--console" (
  "%VPY%" "app\OEMUnlocker.pyw"
) else (
  start "" "%VENV%\Scripts\pythonw.exe" "app\OEMUnlocker.pyw"
)
endlocal

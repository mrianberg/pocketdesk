@echo off
REM PocketDesk host launcher for Windows. Double-click this file.
cd /d "%~dp0"

where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo Python 3 is required. Install it from https://www.python.org/downloads/
  echo During install, tick "Add Python to PATH".
  pause & exit /b 1
)

if not exist .venv (
  echo First-time setup: creating a local environment...
  %PY% -m venv .venv || (echo Could not create a virtual environment. & pause & exit /b 1)
)
call .venv\Scripts\activate.bat

echo Checking dependencies...
python -m pip install -q --upgrade pip >nul 2>nul
python -m pip install -q -r requirements.txt || (echo Dependency install failed. & pause & exit /b 1)

echo.
python host.py %*
echo.
echo PocketDesk host stopped.
pause

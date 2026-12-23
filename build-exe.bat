@echo off
REM Builds PocketDesk-Host.exe on Windows. Double-click this file.
REM Needs Python 3.8+ installed (https://www.python.org/downloads/, tick "Add to PATH").
cd /d "%~dp0"

where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% --version >nul 2>nul
if errorlevel 1 ( echo Python 3 is required. Install from https://www.python.org/downloads/ & pause & exit /b 1 )

echo Installing build tools (first run may take a minute)...
%PY% -m pip install --upgrade pip -q
%PY% -m pip install -r requirements.txt pyinstaller -q || ( echo Install failed. & pause & exit /b 1 )

echo Building...
%PY% -m PyInstaller --clean -y pocketdesk.spec || ( echo Build failed. & pause & exit /b 1 )

echo.
echo ============================================================
echo  Done.  Your program is:   dist\PocketDesk-Host.exe
echo  Share that single .exe — the other person needs viewer.html.
echo ============================================================
pause

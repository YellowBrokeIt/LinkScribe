@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating Python environment...
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Python 3.10+ is required. Install Python from python.org.
    pause
    exit /b 1
  )
)
echo Installing or checking dependencies...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
echo.
.venv\Scripts\python.exe desktop_launcher.py
set "launcher_status=%errorlevel%"
pause
exit /b %launcher_status%

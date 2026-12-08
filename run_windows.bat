@echo off
REM CartPilot - one-click local start on Windows.
REM First run: creates .venv, installs requirements and copies .env.example to .env.
REM Then starts the app on http://localhost:8000  (press Ctrl+C to stop).
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -3 -m venv .venv 2>nul || python -m venv .venv
  if not exist ".venv\Scripts\python.exe" (
    echo Python was not found. Install Python 3.12 from python.org and tick "Add python.exe to PATH".
    pause
    exit /b 1
  )
)

echo Installing / checking requirements...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
  echo Dependency install failed - see the message above.
  pause
  exit /b 1
)

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo Created .env from .env.example - edit it with: notepad .env
)

if not exist "data\real_catalog.json" (
  echo.
  echo One-time step: importing real Amazon.in products - up to 100 per category, with photos, prices and ratings.
  echo Needs internet and takes 1-3 minutes. If it fails, the store still runs with the bundled 177 products.
  ".venv\Scripts\python.exe" -m cartpilot.data.import_catalog
  echo.
)

echo.
echo Starting CartPilot on http://localhost:8000   (ops console: http://localhost:8000/admin)
".venv\Scripts\python.exe" -m cartpilot.server
pause

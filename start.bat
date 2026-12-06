@echo off
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo MeshCore PC is not installed yet / program nie jest jeszcze zainstalowany.
  echo Run install.bat / uruchom install.bat
  pause
  exit /b 1
)
venv\Scripts\python.exe server.py --open
if errorlevel 1 pause

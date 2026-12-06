@echo off
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo Creating Python environment / Tworze srodowisko Python...
  python -m venv venv || goto :err
  venv\Scripts\python.exe -m pip install -q -r requirements.txt || goto :err
)
start "" http://127.0.0.1:8765
venv\Scripts\python.exe server.py
pause
exit /b
:err
echo Setup failed / Instalacja nieudana. Python 3.11+ required / wymagany.
rmdir /s /q venv 2>nul
pause

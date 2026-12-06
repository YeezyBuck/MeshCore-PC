@echo off
chcp 65001 >nul
title MeshCore PC - install / instalacja
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install.ps1" %*
set RC=%ERRORLEVEL%
echo.
pause
exit /b %RC%

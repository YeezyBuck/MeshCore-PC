@echo off
chcp 65001 >nul
title MeshCore PC - uninstall / odinstalowanie
copy /y "%~dp0tools\uninstall.ps1" "%TEMP%\MeshCorePC-uninstall.ps1" >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%TEMP%\MeshCorePC-uninstall.ps1" -InstallDir "%~dp0." %*
echo.
pause

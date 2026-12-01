@echo off
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\lr2\Start-Lab.ps1"
pause

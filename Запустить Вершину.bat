@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Не найдена среда проекта. Инструкция находится в readme.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\open_preview.py
if errorlevel 1 pause


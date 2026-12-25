@echo off
cd /d "%~dp0"
git pull --ff-only
if errorlevel 1 (pause & exit /b 1)
call INSTALL.bat

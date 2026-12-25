@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (echo Please install Python 3.11 or newer first. & pause & exit /b 1)
py -3 -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (pause & exit /b 1)
echo Installed. Open RUN.bat.
pause

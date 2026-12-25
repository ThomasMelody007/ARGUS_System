@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run INSTALL.bat first. & pause & exit /b 1)
.venv\Scripts\python.exe -m pip install pyinstaller
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --onedir --name ARGUS-System launcher.py
if errorlevel 1 (pause & exit /b 1)
echo Launch dist\ARGUS-System\ARGUS-System.exe
pause

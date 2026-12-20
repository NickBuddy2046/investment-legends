@echo off
setlocal
chcp 65001 >nul
set "PY=%LOCALAPPDATA%\InvestmentLegends\mt5-venv\Scripts\python.exe"
if exist "%PY%" goto run
echo Classroom environment missing. Run Classroom-Windows.cmd to install it.
py -3 -E -s -B "%~dp0mt5\readiness.py"
if not errorlevel 1 exit /b 0
echo Check Python x64 3.10-3.14 with Tk. Use classroom\START.html to practice offline.
pause
exit /b 1
:run
"%PY%" -E -s -B "%~dp0mt5\readiness.py"
if errorlevel 1 pause

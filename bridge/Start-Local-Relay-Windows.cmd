@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set "PY=%LOCALAPPDATA%\InvestmentLegends\mt5-venv\Scripts\python.exe"
if exist "%PY%" (
  "%PY%" "%~dp0setup_local.py"
) else (
  py -3 "%~dp0setup_local.py"
)
if errorlevel 1 echo Relay not started. Check Python 3.9+, port 8765, private configuration.
pause

@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set "PY=%LOCALAPPDATA%\InvestmentLegends\mt5-venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Run Setup-MT5-Windows.cmd first.
  exit /b 1
)
"%PY%" "%~dp0snapshot.py" %*
exit /b %errorlevel%

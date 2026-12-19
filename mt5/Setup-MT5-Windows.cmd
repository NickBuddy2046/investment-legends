@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set "VENV=%LOCALAPPDATA%\InvestmentLegends\mt5-venv"
echo Optional MT5 DEMO setup. Installs MetaTrader5 from PyPI into a private Python environment.
echo Requires Windows x64, installed Python x64 3.10-3.14 and a dedicated MT5 Demo terminal.
choice /c YN /m "Install or verify MT5 Python dependency"
if errorlevel 2 exit /b 0
if exist "%VENV%\Scripts\python.exe" goto install
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import sys,struct; assert (3,10) <= sys.version_info[:2] <= (3,14) and struct.calcsize('P')==8" >nul 2>&1
  if not errorlevel 1 goto makepy
)
where python >nul 2>&1
if not errorlevel 1 (
  python -c "import sys,struct; assert (3,10) <= sys.version_info[:2] <= (3,14) and struct.calcsize('P')==8" >nul 2>&1
  if not errorlevel 1 goto makepython
)
echo ERROR: Install official 64-bit Python 3.12 recommended from python.org with Tk support.
goto failed
:makepy
py -3 -m venv "%VENV%"
if errorlevel 1 goto failed
goto install
:makepython
python -m venv "%VENV%"
if errorlevel 1 goto failed
:install
"%VENV%\Scripts\python.exe" -m pip install --only-binary=:all: --index-url https://pypi.org/simple "MetaTrader5==5.0.6231"
if errorlevel 1 goto failed
"%VENV%\Scripts\python.exe" -c "import MetaTrader5,tkinter; print('MetaTrader5',MetaTrader5.__version__,'and Tk import OK')"
if errorlevel 1 goto failed
echo Setup complete. Open dedicated MT5 Demo terminal, then TradeDesk-Windows.cmd.
echo This only verifies imports, NOT broker connection or actual order execution.
pause
exit /b 0
:failed
echo Setup incomplete. Read MT5-START.md; no broker action was sent.
pause
exit /b 1

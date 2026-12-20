@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set "PY=%LOCALAPPDATA%\InvestmentLegends\mt5-venv\Scripts\python.exe"
if not exist "%PY%" goto setup
"%PY%" -c "import MetaTrader5, tkinter, waitress; assert MetaTrader5.__version__ == '5.0.6231'" >nul 2>&1
if errorlevel 1 goto setup
goto open
:setup
call "%~dp0mt5\Setup-MT5-Windows.cmd"
if errorlevel 1 goto fail
if not exist "%PY%" goto fail
"%PY%" -c "import MetaTrader5, tkinter, waitress; assert MetaTrader5.__version__ == '5.0.6231'" >nul 2>&1
if errorlevel 1 goto fail
:open
"%PY%" -E -s -B "%~dp0mt5\demo_launcher.py"
if errorlevel 1 goto fail
exit /b 0
:fail
echo MT5 setup not completed. No broker order sent by setup.
pause
exit /b 1

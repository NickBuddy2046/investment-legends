@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import sys; assert sys.version_info >= (3,9)" >nul 2>&1
  if not errorlevel 1 goto pylaunch
)
where python >nul 2>&1
if not errorlevel 1 (
  python -c "import sys; assert sys.version_info >= (3,9)" >nul 2>&1
  if not errorlevel 1 goto pythonlaunch
)
echo Python 3.9+ not found. Install Python x64 from python.org first, or use the AI upload instructions.
pause
exit /b 1
:pylaunch
py -3 "%~dp0install.py" --interactive %*
set RC=%errorlevel%
pause
exit /b %RC%
:pythonlaunch
python "%~dp0install.py" --interactive %*
set RC=%errorlevel%
pause
exit /b %RC%

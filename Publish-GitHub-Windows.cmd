@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
where py >nul 2>&1
if not errorlevel 1 goto usepy
where python >nul 2>&1
if errorlevel 1 goto fail
python "%~dp0github\publish.py" --guided %*
goto done
:usepy
py -3 "%~dp0github\publish.py" --guided %*
goto done
:fail
echo Install Python 3.9+ and GitHub CLI/Git first. See github\PUBLISH.md.
pause
exit /b 1
:done
set RC=%errorlevel%
pause
exit /b %RC%

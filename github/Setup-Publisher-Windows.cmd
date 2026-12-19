@echo off
setlocal
chcp 65001 >nul
where winget >nul 2>&1
if errorlevel 1 goto fail
echo Optional owner-only setup: install official Git and GitHub CLI via WinGet.
choice /c YN /m "Install missing publisher tools (may prompt for admin)"
if errorlevel 2 exit /b 0
where git >nul 2>&1
if not errorlevel 1 goto gh
winget install --id Git.Git --exact --source winget
if errorlevel 1 goto fail
:gh
where gh >nul 2>&1
if not errorlevel 1 goto done
winget install --id GitHub.cli --exact --source winget
if errorlevel 1 goto fail
:done
echo Close and reopen terminal. Then run Publish-GitHub-Windows.cmd and sign in to your own account.
pause
exit /b 0
:fail
echo Setup incomplete. Install tools from https://git-scm.com and https://cli.github.com manually.
pause
exit /b 1

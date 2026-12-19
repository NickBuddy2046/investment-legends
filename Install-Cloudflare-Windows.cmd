@echo off
setlocal
chcp 65001 >nul
where cloudflared >nul 2>&1
if not errorlevel 1 (
  cloudflared --version
  echo cloudflared detected. Only use a trusted official installation.
  pause
  exit /b 0
)
where winget >nul 2>&1
if errorlevel 1 (
  echo Install official cloudflared via https://developers.cloudflare.com/tunnel/downloads/ and reopen the Desk.
  pause
  exit /b 1
)
echo Optional cloudflared install from the WinGet package catalog. No tunnel is created here.
choice /c YN /m "Install official Cloudflare.cloudflared using winget (may prompt for admin)"
if errorlevel 2 exit /b 0
winget install --id Cloudflare.cloudflared --exact --source winget
if errorlevel 1 (
  echo Install failed. See official Cloudflare downloads.
  pause
  exit /b 1
)
echo Close and reopen the Desk so its PATH includes cloudflared. Only enable temporary tunnel in Demo test.
pause

@echo off
rem Opens the CONSENSUS phone page on this PC's Tailscale address (docs\PHONE_ACCESS.md).
rem Close this window to close the page. It waits up to 5 minutes for Tailscale to connect, so it can
rem also run from the Windows Startup folder at sign-in.
cd /d "%~dp0\..\.."
".venv\Scripts\python.exe" -m integrations.phone.server --host tailscale --wait-for-tailscale 300
pause

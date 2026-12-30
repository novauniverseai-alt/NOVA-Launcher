@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Bridge\NOVABridge.cmd" --tray
cd /d "%~dp0"
set "NOVA_WAIT_BRIDGE=1"
call "%~dp0NOVA.cmd"

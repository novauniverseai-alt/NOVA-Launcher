@echo off
setlocal
cd /d "%~dp0"
set "arch=x86"
if /i "%PROCESSOR_ARCHITECTURE%"=="AMD64" set "arch=x64"
if /i "%PROCESSOR_ARCHITEW6432%"=="AMD64" set "arch=x64"
if not exist "%arch%\NOVABridge.exe" goto failed
if not exist "%arch%\SDL2.dll" goto failed
start "" "%~dp0%arch%\NOVABridge.exe" %1
exit /b
:failed
echo Please extract the entire NOVA Bridge archive.
pause
exit /b 1

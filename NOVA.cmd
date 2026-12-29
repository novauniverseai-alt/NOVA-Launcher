@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\pythonw.exe" goto incomplete
if not exist "runtime\lib\PyQt5\Qt5\bin\QtWebEngineProcess.exe" goto incomplete
if exist "%SystemRoot%\SysWOW64\kernel32.dll" (
 set "sysdir=%SystemRoot%\SysWOW64"
) else (
 set "sysdir=%SystemRoot%\System32"
)
if not exist "%sysdir%\ucrtbase.dll" goto missing
if not exist "%sysdir%\msvcp140.dll" if not exist "runtime\lib\PyQt5\Qt5\bin\msvcp140.dll" goto missing
start "" "%~dp0runtime\pythonw.exe" "%~dp0nova.py"
exit /b
:missing
echo Install Microsoft Visual C++ 2015-2019 Redistributable x86 and Universal CRT.
echo See README.txt for Windows 7 SP1 requirements.
pause
exit /b 1
:incomplete
echo Please extract the complete ZIP archive first.
pause
exit /b 1

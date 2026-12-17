@echo off
rem Double-click to open the menu. Uses the bash that comes with Git for Windows.
for /f "delims=" %%g in ('git --exec-path') do set "BASH=%%g/../../../bin/bash.exe"
"%BASH%" -l "%~dp0rotate.sh"
pause

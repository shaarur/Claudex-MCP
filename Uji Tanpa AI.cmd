@echo off
setlocal
cd /d "%~dp0"
python -m unittest -v
if errorlevel 1 goto done
python trial.py demo
:done
pause

@echo off
cd /d "%~dp0"
set PY=python
where py >nul 2>&1 && set PY=py
%PY% -m pip install -q -r requirements.txt
%PY% mc_macro.py
if errorlevel 1 pause

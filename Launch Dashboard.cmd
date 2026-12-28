@echo off
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --browser.serverAddress localhost
if errorlevel 1 pause

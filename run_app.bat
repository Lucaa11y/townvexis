@echo off
REM Startet die lokale Web-Oberflaeche und oeffnet den Browser (http://127.0.0.1:8765)
cd /d "%~dp0"
call .venv\Scripts\activate.bat
set HF_HUB_DISABLE_XET=1
python -m inthistown web
pause

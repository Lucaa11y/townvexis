@echo off
REM Erzeugt Videos ohne Oberflaeche. Beispiel: produce_batch.bat 3
cd /d "%~dp0"
call .venv\Scripts\activate.bat
set N=%1
if "%N%"=="" set N=1
python -m inthistown produce -n %N%
pause

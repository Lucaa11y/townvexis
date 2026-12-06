@echo off
REM ==== In This Town Shorts Generator - one-time installation (Windows 10/11, 64-bit) ====
REM Needs Python 3.13 (64-bit) from https://www.python.org/downloads/  ("Add python.exe to PATH" ankreuzen)
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3.13) || (set PY=python)
%PY% --version || (echo Python 3.13 wurde nicht gefunden. Bitte installieren und erneut starten. & pause & exit /b 1)
if not exist .venv (
  %PY% -m venv .venv || (echo venv konnte nicht erstellt werden & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt || (echo Paketinstallation fehlgeschlagen & pause & exit /b 1)
python -m pip install --no-deps misaki==0.7.4
python -m inthistown setup || (echo Modell-Download fehlgeschlagen - Internetverbindung pruefen & pause & exit /b 1)
python -m pytest -q tests
echo.
echo Installation fertig. Starte das Programm mit run_app.bat
pause

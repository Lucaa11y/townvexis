@echo off
REM Voice Engine V2: separate venvs for the extra TTS engines (they pin different torch/transformers
REM versions than the main .venv).  Free, local; downloads come from PyPI / PyTorch / Hugging Face.
REM Run from the project root:  tools\voice_lab\setup_engines.bat
REM Needs "py" launcher with Python 3.12 (Qwen3-TTS) and 3.11 (Chatterbox), or uv (preferred).
setlocal
where uv >nul 2>nul
if %errorlevel%==0 (
  uv venv .venv-qwen --python 3.12 || goto :err
  uv pip install --python .venv-qwen\Scripts\python.exe torch torchaudio --index-url https://download.pytorch.org/whl/cu124 || goto :err
  uv pip install --python .venv-qwen\Scripts\python.exe -U qwen-tts soundfile numpy || goto :err
  uv venv .venv-chatterbox --python 3.11 || goto :err
  uv pip install --python .venv-chatterbox\Scripts\python.exe chatterbox-tts soundfile || goto :err
  uv pip install --python .venv-chatterbox\Scripts\python.exe torch torchaudio --index-url https://download.pytorch.org/whl/cu124 --reinstall-package torch --reinstall-package torchaudio || goto :err
) else (
  py -3.12 -m venv .venv-qwen || goto :err
  .venv-qwen\Scripts\python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124 || goto :err
  .venv-qwen\Scripts\python -m pip install -U qwen-tts soundfile numpy || goto :err
  py -3.11 -m venv .venv-chatterbox || goto :err
  .venv-chatterbox\Scripts\python -m pip install chatterbox-tts soundfile || goto :err
)
.venv-qwen\Scripts\python -c "import torch;print('qwen venv cuda', torch.cuda.is_available())"
.venv-chatterbox\Scripts\python -c "import torch;print('chatterbox venv cuda', torch.cuda.is_available())"
echo OK
exit /b 0
:err
echo SETUP FAILED - see the message above
exit /b 1

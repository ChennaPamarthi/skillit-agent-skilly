@echo off
cd /d "%~dp0.."
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
if not exist ".venv\Scripts\python.exe" (
  echo Project virtual environment not found. Create it and install requirements first.
  exit /b 2
)
.venv\Scripts\python.exe mlflow_eval\evaluate.py --all-documents %*
exit /b %ERRORLEVEL%

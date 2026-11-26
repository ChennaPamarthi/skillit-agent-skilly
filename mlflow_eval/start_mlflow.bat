@echo off
cd /d "%~dp0.."
if not exist "mlflow_eval\artifacts" mkdir "mlflow_eval\artifacts"
if not exist ".venv\Scripts\mlflow.exe" (
  echo MLflow is not installed in this project's .venv.
  echo Run: .venv\Scripts\python.exe -m pip install -r mlflow_eval\requirements-eval.txt
  exit /b 2
)
echo Starting MLflow at http://127.0.0.1:5000
echo Keep this window open while running an evaluation.
.venv\Scripts\mlflow.exe server --host 127.0.0.1 --port 5000 --workers 1 --backend-store-uri sqlite:///mlflow_eval/mlflow.db --serve-artifacts --artifacts-destination ./mlflow_eval/artifacts

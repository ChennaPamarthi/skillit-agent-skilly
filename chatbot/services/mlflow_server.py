"""Start the local MLflow tracking server on demand for staff evaluations."""
from __future__ import annotations

import atexit
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

_process = None
_lock = threading.Lock()


def _is_reachable(uri: str) -> bool:
    try:
        # The UI root can be slow while MLflow initializes its frontend. Use
        # MLflow's lightweight API health endpoint for startup/readiness checks.
        with urlopen(uri.rstrip("/") + "/api/3.0/mlflow/server-info", timeout=3) as response:
            return 200 <= response.status < 400
    except (URLError, TimeoutError, OSError):
        return False


def _stop_started_process() -> None:
    if _process is not None and _process.poll() is None:
        _process.terminate()


atexit.register(_stop_started_process)


def ensure_mlflow_server(project_root: Path, uri: str) -> bool:
    """Ensure MLflow is reachable; start the local server only when needed.

    Returns True when this process started MLflow, False when it was already up.
    Remote tracking servers are never started locally.
    """
    global _process
    if _is_reachable(uri):
        return False

    local_uris = {"http://127.0.0.1:5000", "http://localhost:5000"}
    if uri.rstrip("/") not in local_uris:
        raise RuntimeError(f"MLflow tracking server is not reachable at {uri}.")

    with _lock:
        if _is_reachable(uri):
            return False
        if _process is not None and _process.poll() is not None:
            _process = None

        artifacts = project_root / "mlflow_eval" / "artifacts"
        logs = project_root / "mlflow_eval" / "mlflow-server.log"
        artifacts.mkdir(parents=True, exist_ok=True)
        log_handle = logs.open("ab")
        creationflags = 0
        startupinfo = None
        if os.name == "nt":
            creationflags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                             | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

        try:
            _process = subprocess.Popen(
                [
                    sys.executable, "-m", "mlflow", "server",
                    "--host", "127.0.0.1", "--port", "5000",
                    "--workers", "1",
                    "--backend-store-uri", "sqlite:///mlflow_eval/mlflow.db",
                    "--serve-artifacts", "--artifacts-destination", "./mlflow_eval/artifacts",
                ],
                cwd=project_root,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=creationflags,
                startupinfo=startupinfo,
            )
        finally:
            log_handle.close()

        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if _process.poll() is not None:
                raise RuntimeError(
                    f"MLflow server stopped during startup. See {logs} for details."
                )
            if _is_reachable(uri):
                return True
            time.sleep(0.5)

        _process.terminate()
        raise RuntimeError(f"MLflow server did not become ready within 60 seconds. See {logs} for details.")

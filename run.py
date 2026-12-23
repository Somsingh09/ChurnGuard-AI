"""
Single-command launcher for the Customer Churn Prediction System.
1. Ensures dataset & trained ML model exist (pass --retrain to force retraining).
2. Finds available ports (default 8000 for FastAPI, 5173 for Vite) so port conflicts never crash startup.
3. Starts FastAPI backend and React Vite frontend with matching VITE_API_URL.
"""
from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
TELCO_MODEL_PATH = ROOT_DIR / "data" / "datasets" / "telco_sample" / "model.joblib"
FRONTEND_DIR = ROOT_DIR / "frontend"


def find_free_port(preferred: int, max_tries: int = 20) -> int:
    for offset in range(max_tries):
        port = preferred + offset
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"No free port found near {preferred}.")


def kill_process_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        proc.terminate()


def main() -> None:
    retrain = "--retrain" in sys.argv
    if retrain or not TELCO_MODEL_PATH.exists():
        print("[1/3] Preparing & training sample Telco dataset...")
        subprocess.run(
            [
                sys.executable,
                "-c",
                "from backend.dataset_manager import ensure_sample_telco_registered; "
                "from backend.trainer import train_dataset; "
                "ds = ensure_sample_telco_registered(); train_dataset(ds)",
            ],
            cwd=str(ROOT_DIR),
            check=True,
        )
    else:
        print("[1/3] Sample dataset model found. Skipping initial training (pass --retrain to re-run).")

    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        raise RuntimeError("npm not found in PATH. Please install Node.js.")

    backend_port = find_free_port(8000)
    frontend_port = find_free_port(5173)

    if backend_port != 8000:
        print(f"Note: Port 8000 is already in use; using port {backend_port} for backend.")
    if frontend_port != 5173:
        print(f"Note: Port 5173 is already in use; using port {frontend_port} for frontend.")

    backend_url = f"http://127.0.0.1:{backend_port}"
    frontend_url = f"http://localhost:{frontend_port}"

    print(f"[2/3] Starting FastAPI backend on {backend_url} ...")
    backend_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(backend_port),
        ],
        cwd=str(ROOT_DIR),
    )

    frontend_env = os.environ.copy()
    frontend_env["VITE_API_URL"] = backend_url

    print(f"[3/3] Starting React frontend on {frontend_url} ...")
    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "dev", "--", "--port", str(frontend_port)],
        cwd=str(FRONTEND_DIR),
        env=frontend_env,
    )

    print("\nApplication is running!")
    print(f"  Frontend: {frontend_url}")
    print(f"  Backend : {backend_url}/docs")
    print("Press Ctrl+C to stop both servers.\n")

    def shutdown(_signum=None, _frame=None):
        print("\nShutting down servers...")
        kill_process_tree(frontend_proc)
        kill_process_tree(backend_proc)
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        while True:
            if backend_proc.poll() is not None:
                print("Backend process exited unexpectedly.")
                shutdown()
            if frontend_proc.poll() is not None:
                print("Frontend process exited unexpectedly.")
                shutdown()
            time.sleep(1)
    except KeyboardInterrupt:
        shutdown()


if __name__ == "__main__":
    main()

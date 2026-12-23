# Single script to train the model (if needed) and start both backend & frontend servers
$ErrorActionPreference = "Stop"

$pythonExe = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

& $pythonExe run.py @args

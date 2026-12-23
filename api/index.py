"""
Vercel serverless entrypoint for the ChurnGuard AI FastAPI backend.
Mounts the FastAPI app under `/api` so all frontend `/api/*` calls route seamlessly.
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database import init_db
from backend.dataset_manager import ensure_datasets_dir, ensure_sample_telco_registered
from backend.main import app as fastapi_app

# Eagerly initialize writable /tmp SQLite DB and seed bundled datasets on cold start
ensure_datasets_dir()
init_db()
ensure_sample_telco_registered()

app = FastAPI(title="ChurnGuard AI API", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", fastapi_app)

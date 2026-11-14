"""SRE Copilot - Backend Server Entrypoint.

Allows running the backend directly from the `backend/` directory or project root:
    python backend/main.py
    uvicorn backend.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure backend/src and root src are on sys.path
_backend_dir = Path(__file__).resolve().parent
_root_dir = _backend_dir.parent

for p in [
    _backend_dir / "src",
    _root_dir / "src",
    _root_dir,
]:
    if p.is_dir() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

from advanced_rag.api.main import app, run

if __name__ == "__main__":
    run()


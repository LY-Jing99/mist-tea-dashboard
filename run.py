"""One-click local launcher for MIST TEA.

In VS Code:
  1. Open the `mist-tea` folder.
  2. Select `.venv\\Scripts\\python.exe` as the interpreter.
  3. Open this file and click Run, or press F5.
  4. Open http://127.0.0.1:8000 in a browser.

This is a web application: Python serves the API and the frontend files.
Do not open frontend/index.html directly; it needs the API server.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

import uvicorn  # noqa: E402


def main() -> None:
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()

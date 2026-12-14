"""
ServiceSphere - Separated Architecture Launcher
Allows running the project seamlessly with frontend, backend, and database cleanly separated.

Usage:
  python run.py
"""
import os
import sys

# Ensure root and backend directories are in python path
ROOT_DIR = os.path.abspath(os.path.dirname(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")

if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from backend.app import app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0").strip() in ("1", "true", "True")
    print(f"ServiceSphere (Separated Architecture) running at: http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=debug)

"""
StoryForge Sidecar Entry Point
Wraps the existing Flask app for PyInstaller packaging.
Binds to 127.0.0.1:{port} (configurable via SIDECAR_PORT env var).
"""

import os
import sys
import argparse

# Windows UTF-8 support
if sys.platform == 'win32':
    os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')

# Resolve backend directory
# In development: backend/ is at ../../backend relative to this file
# In PyInstaller bundle: backend code is bundled alongside
_entry_dir = os.path.dirname(os.path.abspath(__file__))
_dev_backend = os.path.normpath(os.path.join(_entry_dir, '..', '..', 'backend'))

if os.path.exists(os.path.join(_dev_backend, 'app', '__init__.py')):
    sys.path.insert(0, _dev_backend)
else:
    # Running from PyInstaller bundle — backend bundled at same level
    sys.path.insert(0, _entry_dir)

from app import create_app
from app.config import Config


def main():
    parser = argparse.ArgumentParser(description='StoryForge Sidecar')
    parser.add_argument('--port', type=int, default=None, help='Override port (default: 5001)')
    parser.add_argument('--db-path', type=str, default=None, help='Override SQLite DB path')
    args = parser.parse_args()

    # Allow env var override for port
    port = args.port or int(os.environ.get('SIDECAR_PORT', '5001'))

    # Override DB path if provided
    if args.db_path:
        os.environ['DB_PATH'] = args.db_path

    if getattr(sys, "frozen", False):
        home = os.environ.setdefault("STORYFORGE_HOME", os.path.join(os.path.expanduser("~"), ".storyforge"))
        os.makedirs(home, exist_ok=True)
        os.environ.setdefault("DB_PATH", os.path.join(home, "storyforge.db"))

    # Skip config validation in sidecar mode (LLM key may not be needed for all operations)
    app = create_app()

    print(f"[StoryForge Sidecar] Starting on 127.0.0.1:{port}", flush=True)
    app.run(host='127.0.0.1', port=port, debug=False, threaded=True)


if __name__ == '__main__':
    main()

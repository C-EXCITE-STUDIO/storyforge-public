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

def watch_desktop(pid):
    # The one-file bootloader uses a second process. Observe the desktop
    # directly so a crashed parent cannot leave the local API running.
    import ctypes
    import threading
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if not handle:
        raise OSError("Desktop process missing")

    def watch():
        kernel.WaitForSingleObject(handle, 0xFFFFFFFF)
        os._exit(0)

    threading.Thread(target=watch, daemon=True).start()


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
        # Read only the user's local settings. Do not expand arbitrary
        # variables or ship credentials in the one-file archive.
        from dotenv import dotenv_values
        settings = dotenv_values(os.path.join(home, ".env"), interpolate=False)
        for key, value in settings.items():
            if value and key.startswith(("LLM_", "MODEL_T", "WOSHI_")):
                os.environ.setdefault(key, value)

    if sys.platform == "win32" and os.getenv("STORYFORGE_DESKTOP_PID"):
        watch_desktop(int(os.environ["STORYFORGE_DESKTOP_PID"]))

    # Resolve storage before importing Config and SQLAlchemy.
    from app import create_app
    from app.services.timeline_engine import recover_desktop
    from werkzeug.serving import make_server

    app = create_app()

    @app.get("/desktop-ready")
    def ready():
        return {"instance": os.getenv("STORYFORGE_INSTANCE")}

    server = make_server("127.0.0.1", port, app, threaded=True)
    if os.getenv("STORYFORGE_DESKTOP_PID"):
        recover_desktop()

    print(f"[StoryForge Sidecar] Starting on 127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()

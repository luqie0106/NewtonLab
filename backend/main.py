"""Run with `python -m backend.main` after building frontend/dist."""
import argparse
from pathlib import Path
import sys

from backend.api import Api


def resource_root():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def create_window(dev=False):
    import webview
    entry = resource_root() / "frontend" / "dist" / "index.html"
    if not dev and not entry.exists():
        raise FileNotFoundError("Build frontend first: cd frontend && npm ci && npm run build")
    return webview.create_window("NewtonLab · 牛顿环干涉实验", "http://localhost:5173" if dev else str(entry),
                          js_api=Api(), width=1440, height=960, min_size=(1050, 740),
                          background_color="#10161b", text_select=True)


def main():
    import webview
    parser = argparse.ArgumentParser(description="NewtonLab desktop")
    parser.add_argument("--dev", action="store_true", help="Load local Vite dev server")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    create_window(args.dev)
    # pywebview serves only static bundled files on a private loopback port.
    # No independent server or HTTP API is used.
    webview.start(gui="edgechromium" if sys.platform == "win32" else None, debug=args.debug)


if __name__ == "__main__":
    main()

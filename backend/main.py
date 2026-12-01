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
    parser = argparse.ArgumentParser(description="NewtonLab desktop")
    parser.add_argument("--dev", action="store_true", help="Load local Vite dev server")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--self-test", metavar="JSON_PATH", help="Verify packaged native kernels without opening a GUI")
    args = parser.parse_args()
    if args.self_test:
        import json
        from dataclasses import asdict
        from backend.physics.model import Parameters
        from backend import _native
        import numpy as np
        # This path executes inside the actual frozen EXE in Windows CI.
        np.testing.assert_array_equal(_native.rasterize(np.full((2, 3), 127, dtype=np.uint8), 8), 127)
        api = Api()
        for mode in ("mono", "white"):
            frame = api.simulate(asdict(Parameters(mode=mode)))
            if frame["centerIntensity"] != 0 or not frame["image"].startswith("data:image/png;base64,"):
                raise RuntimeError(f"Native render failed for {mode}")
        if not all(item["passed"] for item in api.validate()):
            raise RuntimeError("Physics validation failed")
        Path(args.self_test).write_text(json.dumps({"passed": True, "frozen": bool(getattr(sys, "frozen", False)),
            "nativeRaster": True, "monoAndWhiteRender": True, "validationCases": 6}), encoding="utf-8")
        return
    import webview
    create_window(args.dev)
    # pywebview serves only static bundled files on a private loopback port.
    # No independent server or HTTP API is used.
    webview.start(gui="edgechromium" if sys.platform == "win32" else None, debug=args.debug)


if __name__ == "__main__":
    main()

"""Native rasterization; send a lossless image rather than reactive pixel arrays."""
import base64
from dataclasses import asdict
from io import BytesIO

from PIL import Image
from backend import _native
from .model import radial_profile, rings, thickness


def render(p):
    radius, light, rgb = radial_profile(p)
    # Exact radial symmetry: transport the lower-right quadrant and mirror it
    # at integer pixel boundaries. Full image is still 1024² with identical pixels.
    pixels = _native.rasterize(rgb, 1024, quadrant=True)
    output = BytesIO()
    # Pillow uses native PNG encoding. Low compression trades a small payload
    # increase for responsiveness; no image server or temporary frame files.
    Image.fromarray(pixels).save(output, format="PNG", compress_level=1)
    uri = "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    stride = 8
    return {"parameters": asdict(p), "image": uri, "imageLayout": "quadrant",
            "radius": radius[::stride].tolist(), "intensity": light[::stride].tolist(),
            "thickness": thickness(radius[::stride], p).tolist(), "rings": rings(p),
            "centerIntensity": float(light[0]), "pixelPitch": 2 * p.extent / 1024}

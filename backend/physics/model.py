"""Two-beam reflection interference; all inputs and calculations use SI units."""
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
import math

import numpy as np
from scipy.signal import find_peaks
from backend import _native


@dataclass(frozen=True)
class Parameters:
    wavelength: float = 589.3e-9
    curvature: float = 1.0
    index: float = 1.0
    gap: float = 0.0
    extent: float = 3e-3  # half-width of the square observation area
    visibility: float = 1.0
    geometry: str = "paraxial"
    mode: str = "mono"

    def __post_init__(self):
        bounds = {"wavelength": (380e-9, 780e-9), "curvature": (0.2, 5),
                  "index": (1, 1.45), "gap": (0, 2e-6), "extent": (0.5e-3, 5e-3),
                  "visibility": (0, 1)}
        for name, (low, high) in bounds.items():
            value = getattr(self, name)
            if not isinstance(value, (float, int)) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"{name} must be finite and in [{low}, {high}] SI")
        if self.geometry not in ("paraxial", "spherical") or self.mode not in ("mono", "white"):
            raise ValueError("Unsupported geometry or light mode")


def thickness(r, p):
    r = np.asarray(r)
    if p.geometry == "spherical":
        # Rationalized sag avoids cancellation near the origin.
        return p.gap + r * r / (p.curvature + np.sqrt(p.curvature**2 - r * r))
    return p.gap + r * r / (2 * p.curvature)


def intensity(r, p, wavelength=None):
    opd = 2 * p.index * thickness(r, p)
    # pi phase reversal at film -> lower glass; normalization by 2*(I1+I2).
    return (1 - p.visibility * np.cos(2 * np.pi * opd / (wavelength or p.wavelength))) / 2


def ring_radius(order, p, bright=False):
    sag = (order + (0.5 if bright else 0)) * p.wavelength / (2 * p.index) - p.gap
    if sag < 0 or sag > p.curvature:
        return None
    return math.sqrt(2 * p.curvature * sag - (sag * sag if p.geometry == "spherical" else 0))


def rings(p):
    last = math.ceil(2 * p.index * float(thickness(p.extent, p)) / p.wavelength)
    items = []
    for k in range(last + 1):
        dark, bright = ring_radius(k, p), ring_radius(k, p, True)
        if (dark is not None and dark <= p.extent) or (bright is not None and bright <= p.extent):
            items.append({"order": k, "dark": dark if dark is not None and dark <= p.extent else None,
                          "bright": bright if bright is not None and bright <= p.extent else None})
    return items


def matching_functions(wavelength_nm):
    """Wyman et al. (2013) analytic approximation of CIE 1931 2° XYZ CMFs."""
    w = np.asarray(wavelength_nm)
    def gaussian(center, left, right):
        t = (w - center) * np.where(w < center, left, right)
        return np.exp(-0.5 * t * t)
    x = 1.056 * gaussian(599.8, .0264, .0323) + .362 * gaussian(442, .0624, .0374) - .065 * gaussian(501.1, .049, .0382)
    y = .821 * gaussian(568.8, .0213, .0247) + .286 * gaussian(530.9, .0613, .0322)
    z = 1.217 * gaussian(437, .0845, .0278) + .681 * gaussian(459, .0385, .0725)
    return np.stack([x, y, z], axis=-1)


@lru_cache(maxsize=1)
def spectral_weights():
    nm = np.arange(380., 781., 5.)
    cmf = matching_functions(nm)
    weights = np.ones(len(nm))
    weights[[0, -1]] = .5  # trapezoidal quadrature
    cmf *= weights[:, None]
    return nm * 1e-9, cmf


def spectral_profile(r, p):
    """Equal-energy illuminant E, 380–780 nm / 5 nm; native integration."""
    wavelengths, cmf = spectral_weights()
    opd = 2 * p.index * thickness(r, p)
    xyz = _native.integrate_spectrum(np.ascontiguousarray(opd), wavelengths, cmf, p.visibility)
    # XYZ -> linear sRGB; illuminant E is intentionally not adapted to D65.
    matrix = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.204, 1.057]])
    rgb = xyz @ matrix.T
    white = (cmf.sum(axis=0) / cmf[:, 1].sum()) @ matrix.T
    rgb = np.clip(rgb / white.max(), 0, 1)  # fixed exposure, never per-radius normalization
    srgb = np.where(rgb <= .0031308, 12.92 * rgb, 1.055 * rgb**(1 / 2.4) - .055)
    return xyz[:, 1], np.rint(255 * srgb).astype(int)


def radial_profile(p, count=8193):
    r = np.linspace(0, math.sqrt(2) * p.extent, count)
    if p.mode == "white":
        light, rgb = spectral_profile(r, p)
    else:
        light = intensity(r, p)
        xyz = matching_functions(np.array([p.wavelength * 1e9]))[0]
        base = np.clip(np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.204, 1.057]]) @ xyz, 0, None)
        base /= base.max()
        rgb = np.rint(255 * np.clip(light[:, None] * base, 0, 1)**(1 / 2.2)).astype(int)
    return r, light, rgb.astype(np.uint8)


def profile(p, count=8193):
    """Numeric reference/profile API; desktop transport sends a native raster instead."""
    r, light, rgb = radial_profile(p, count)
    stride = 8
    return {"parameters": asdict(p), "radiusMax": float(r[-1]), "rgb": rgb.tolist(),
            "radius": r[::stride].tolist(), "intensity": light[::stride].tolist(),
            "thickness": thickness(r[::stride], p).tolist(), "rings": rings(p),
            "centerIntensity": float(light[0]), "pixelPitch": 2 * p.extent / 1024}


def numeric_minima(p, samples=32769):
    if p.mode != "mono" or p.visibility < .05:
        raise ValueError("暗环读数需要单色光且可见度 ≥ 0.05")
    r = np.linspace(0, p.extent, samples)
    values = intensity(r, p)
    peaks, _ = find_peaks(-values)
    # Quadratic sub-sample interpolation uses sampled intensities, not analytic radii.
    offset = .5 * (values[peaks - 1] - values[peaks + 1]) / (values[peaks - 1] - 2 * values[peaks] + values[peaks + 1])
    return (peaks + offset) * (r[1] - r[0])


def point(p, radius):
    if not math.isfinite(radius) or not 0 <= radius <= math.sqrt(2) * p.extent:
        raise ValueError("Radius outside the observation area")
    t = float(thickness(radius, p))
    return {"radius": radius, "thickness": t, "opd": 2 * p.index * t,
            "phase": 4 * math.pi * p.index * t / p.wavelength + math.pi}


def validation():
    p = Parameters()
    base = numeric_minima(p)[:8]
    wave = numeric_minima(replace(p, wavelength=700e-9))[:8]
    curve = numeric_minima(replace(p, curvature=1.5))[:8]
    indices = np.arange(1, 9)
    error = float(np.max(np.abs(base**2 / (indices * p.wavelength * p.curvature) - 1)))
    wave_error = float(np.max(np.abs(wave / base - math.sqrt(700 / 589.3))))
    curve_error = float(np.max(np.abs(curve / base - math.sqrt(1.5))))
    shifted = replace(p, gap=p.wavelength / 4)
    shift_radius = numeric_minima(shifted)[0]
    return [
        {"name": "波长增大，同级暗环外扩", "passed": bool(np.all(wave > base)), "detail": "589.3 → 700 nm；对比前 8 级数值极小值"},
        {"name": "曲率半径增大，暗环外扩", "passed": bool(np.all(curve > base)), "detail": "1.0 → 1.5 m；对比前 8 级数值极小值"},
        {"name": "接触中心的半波损失", "passed": float(intensity(0, p)) < 1e-12, "detail": f"反射光中心归一化光强 = {float(intensity(0, p)):.2g}"},
        {"name": "rₖ² 与级次线性关系", "passed": error < 1e-5, "detail": f"采样极小值对独立解析式，最大相对偏差 {error:.2e}"},
        {"name": "r ∝ √λ，r ∝ √R", "passed": max(wave_error, curve_error) < 1e-5, "detail": f"数值半径比对平方根比例，最大绝对偏差 {max(wave_error, curve_error):.2e}"},
        {"name": "中心间隙改变条纹与中心光强", "passed": bool(abs(float(intensity(0, shifted)) - 1) < 1e-12 and shift_radius < base[0]), "detail": f"间隙 λ/4：中心光强 0 → 1，首环 {base[0]*1e3:.4f} → {shift_radius*1e3:.4f} mm"},
    ]

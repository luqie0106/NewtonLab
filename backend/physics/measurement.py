"""Virtual ruler and ordinary least squares on independently sampled data."""
from dataclasses import asdict
import math

import numpy as np
from scipy.stats import linregress

from .model import numeric_minima, thickness


def measure(p, radius, order, noise_um=0, seed=None):
    if not isinstance(order, int) or not 1 <= order <= 1000:
        raise ValueError("环级次须为 1–1000 的整数")
    if not math.isfinite(radius) or not 0 < radius < p.extent:
        raise ValueError("请选择视场内非中心的暗环")
    if not math.isfinite(noise_um) or not 0 <= noise_um <= 50:
        raise ValueError("读数标准差须在 0–50 μm")
    minima = numeric_minima(p)
    if not len(minima):
        raise ValueError("当前视场内没有完整暗环")
    selected = float(minima[np.argmin(abs(minima - radius))])
    # Diameter endpoints are resolved by a 1024-pixel virtual microscope.
    pitch = 2 * p.extent / 1024
    rng = np.random.default_rng(seed)
    left, right = np.round(np.array([-selected, selected]) / pitch) * pitch
    left, right = np.array([left, right]) + rng.normal(0, noise_um * 1e-6, 2)
    diameter = float(right - left)
    return {"order": order, "left": float(left), "right": float(right), "diameter": diameter,
            "diameterSquared": diameter**2, "sampledRadius": selected, "noiseUm": noise_um,
            "source": "数值极小值 + 1024 px 标尺 + 读数噪声", "parameters": asdict(p)}


def auto_measure(p, noise_um=0, seed=None):
    result = []
    for i, r in enumerate(numeric_minima(p)[:16]):
        order = round(2 * p.index * float(thickness(r, p)) / p.wavelength)
        if order > 0:
            result.append(measure(p, float(r), order, noise_um, None if seed is None else seed + i))
    return result


def fit(p, rows, target):
    if p.mode != "mono" or p.geometry != "paraxial":
        raise ValueError("线性反演适用于单色光近轴模型；球面模型请先切换近轴近似")
    if target not in ("curvature", "wavelength"):
        raise ValueError("Unknown inversion target")
    if len(rows) < 3:
        raise ValueError("至少需要 3 个不同级次的读数")
    if any(row.get("parameters") != asdict(p) for row in rows):
        raise ValueError("读数与当前参数不一致，请重新测量")
    x = np.array([r["order"] for r in rows], dtype=float)
    y = np.array([r["diameterSquared"] for r in rows], dtype=float)
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)) or len(set(x)) != len(x) or np.any(y <= 0):
        raise ValueError("测量数据必须有限、直径平方为正，且级次不能重复")
    result = linregress(x, y)
    if result.slope <= 0:
        raise ValueError("拟合斜率非正，请检查级次与标尺读数")
    known = p.wavelength if target == "curvature" else p.curvature
    inferred = result.slope * p.index / (4 * known)
    reference = getattr(p, target)
    residual = y - (result.intercept + result.slope * x)
    return {"target": target, "value": inferred, "reference": reference,
            "relativeError": (inferred / reference - 1), "slope": result.slope,
            "intercept": result.intercept, "rSquared": result.rvalue**2,
            "standardError": result.stderr * p.index / (4 * known),
            "rmse": float(np.sqrt(np.mean(residual**2))), "residuals": residual.tolist()}

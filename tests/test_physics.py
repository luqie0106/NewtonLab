from dataclasses import asdict, replace
import json
import math
import base64
from io import BytesIO

import numpy as np
import pytest
from PIL import Image

from backend.api import Api, measurement_csv
from backend.physics.model import (Parameters, intensity, numeric_minima, point,
                                   profile, ring_radius, spectral_profile, thickness, validation)
from backend.physics.measurement import auto_measure, fit, measure


def test_standard_dark_ring_and_bright_condition():
    p = Parameters()
    for k in range(1, 12):
        assert ring_radius(k, p)**2 == pytest.approx(k * p.wavelength * p.curvature)
        assert intensity(ring_radius(k, p), p) == pytest.approx(0, abs=1e-12)
        assert intensity(ring_radius(k, p, True), p) == pytest.approx(1)


def test_spherical_thickness_and_opd():
    p = Parameters(geometry="spherical", gap=1e-7, index=1.33)
    r = .004
    sag = p.curvature - math.sqrt(p.curvature**2 - r**2)
    assert thickness(r, p) == pytest.approx(p.gap + sag, rel=1e-10)
    value = point(p, r)
    assert value["opd"] == pytest.approx(2 * p.index * (p.gap + sag))
    assert value["phase"] == pytest.approx(2 * math.pi * value["opd"] / p.wavelength + math.pi)


def test_half_wave_and_visibility():
    assert intensity(0, Parameters()) == 0
    assert intensity(0, Parameters(visibility=.6)) == pytest.approx(.2)
    assert np.all(intensity(np.linspace(0, .003, 100), Parameters(visibility=0)) == .5)


@pytest.mark.parametrize("geometry", ["paraxial", "spherical"])
@pytest.mark.parametrize("index,gap", [(1, 0), (1.33, 0), (1.2, 2e-7)])
def test_independent_numeric_minima(geometry, index, gap):
    p = Parameters(geometry=geometry, index=index, gap=gap)
    minima = numeric_minima(p)
    first = math.floor(2 * index * gap / p.wavelength) + 1
    expected = np.array([ring_radius(k, p) for k in range(first, first + len(minima))])
    np.testing.assert_allclose(minima, expected, atol=2e-10, rtol=1e-6)


def test_nonzero_gap_missing_orders_and_center():
    p = Parameters(gap=589.3e-9 / 4)
    assert intensity(0, p) == pytest.approx(1)
    assert ring_radius(0, p) is None
    assert ring_radius(1, p)**2 == pytest.approx(p.wavelength * p.curvature / 2)


def test_white_integration_contact_flat_and_color_bounds():
    r = np.linspace(0, .003, 2048)
    light, rgb = spectral_profile(r, Parameters(mode="white"))
    assert light[0] == pytest.approx(0)
    assert np.all(rgb[0] == 0)
    assert np.all((rgb >= 0) & (rgb <= 255))
    assert np.std(light[-200:]) < .015  # finite-bandwidth coherence washes out
    flat, flat_rgb = spectral_profile(r, Parameters(mode="white", visibility=0))
    np.testing.assert_allclose(flat, .5)
    np.testing.assert_allclose(flat_rgb, np.tile(flat_rgb[0], (len(r), 1)))


@pytest.mark.parametrize("index,gap", [(1, 0), (1.33, 1e-7)])
def test_sampled_measurement_and_generalized_fit(index, gap):
    p = Parameters(index=index, gap=gap)
    rows = auto_measure(p, seed=7)
    assert len(rows) >= 8
    assert rows[0]["diameter"] != 2 * ring_radius(rows[0]["order"], p)  # quantized, not copied
    for target in ("curvature", "wavelength"):
        fitted = fit(p, rows, target)
        assert abs(fitted["relativeError"]) < .004
        assert fitted["rSquared"] > .9999
    assert fit(p, rows, "curvature")["intercept"] == pytest.approx(-8 * p.curvature * gap, abs=2e-8)


def test_noise_seed_and_manual_selection():
    p = Parameters()
    a = measure(p, .0012, 2, 5, seed=10)
    assert a == measure(p, .0012, 2, 5, seed=10)
    assert a["diameter"] != measure(p, .0012, 2, 0, seed=10)["diameter"]
    assert a["sampledRadius"] == pytest.approx(math.sqrt(2 * p.wavelength), rel=1e-6)


@pytest.mark.parametrize("kwargs", [{"wavelength": 0}, {"curvature": float('nan')}, {"index": 1.52}, {"gap": -1e-9}, {"extent": 1}, {"visibility": 1.1}, {"mode": "laser"}, {"geometry": "unknown"}])
def test_parameter_boundaries(kwargs):
    with pytest.raises(ValueError):
        Parameters(**kwargs)


def test_fit_rejects_stale_or_unidentifiable_data():
    p = Parameters()
    rows = auto_measure(p)
    for changed in (replace(p, wavelength=600e-9), replace(p, geometry="spherical")):
        with pytest.raises(ValueError):
            fit(changed, rows, "curvature")
    with pytest.raises(ValueError):
        fit(p, [rows[0]] * 3, "curvature")
    with pytest.raises(ValueError):
        auto_measure(replace(p, mode="white"))
    with pytest.raises(ValueError):
        auto_measure(replace(p, visibility=0))


def test_bridge_json_contract_and_si_units():
    api = Api()
    p = Parameters(wavelength=532e-9, gap=.1e-6, extent=2e-3)
    data = json.loads(json.dumps(api.simulate(asdict(p)), allow_nan=False))
    assert set(data) == {"parameters", "image", "imageLayout", "radius", "intensity", "thickness", "rings", "centerIntensity", "pixelPitch"}
    assert data["image"].startswith("data:image/png;base64,")
    image = Image.open(BytesIO(base64.b64decode(data["image"].split(",", 1)[1])))
    assert image.size == (512, 512) and data["imageLayout"] == "quadrant"
    assert data["radius"][-1] == pytest.approx(math.sqrt(2) * .002)
    assert data["thickness"][0] == pytest.approx(.1e-6)
    rows = api.auto_measure(asdict(p), 0)
    json.dumps(api.fit(asdict(p), rows, "curvature"), allow_nan=False)
    assert "diameter_squared_m2" in measurement_csv(rows)
    assert all(v["passed"] for v in json.loads(json.dumps(api.validate())))


def test_extreme_supported_parameters_are_finite():
    p = Parameters(wavelength=380e-9, curvature=.2, index=1.45, gap=2e-6, extent=5e-3, geometry="spherical", mode="white")
    data = profile(p)
    json.dumps(data, allow_nan=False)
    assert len(data["rings"]) > 100

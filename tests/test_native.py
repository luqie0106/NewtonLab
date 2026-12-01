"""Native kernels must agree with independent NumPy paths and retain pixel geometry."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from backend import _native
from backend.physics.model import Parameters, radial_profile, spectral_weights, thickness


@pytest.mark.parametrize("geometry", ["paraxial", "spherical"])
@pytest.mark.parametrize("visibility,index,gap", [(1., 1., 0.), (.6, 1.33, 2e-7), (0., 1.45, 2e-6)])
def test_native_spectrum_against_numpy(geometry, visibility, index, gap):
    p = Parameters(geometry=geometry, visibility=visibility, index=index, gap=gap, curvature=.2, extent=.005)
    r = np.linspace(0, np.sqrt(2) * p.extent, 8193)
    opd = 2 * p.index * thickness(r, p)
    wavelengths, cmf = spectral_weights()
    spectrum = (1 - visibility * np.cos(2 * np.pi * opd[:, None] / wavelengths)) / 2
    expected = spectrum @ cmf / cmf[:, 1].sum()
    actual = _native.integrate_spectrum(opd, wavelengths, cmf, visibility)
    np.testing.assert_allclose(actual, expected, atol=3e-13, rtol=3e-13)


@pytest.mark.parametrize("mode", ["mono", "white"])
@pytest.mark.parametrize("size", [63, 1024])
def test_raster_matches_numpy_pixel_coordinates(mode, size):
    _, _, rgb = radial_profile(Parameters(mode=mode, gap=.2e-6, geometry="spherical"))
    y, x = np.mgrid[:size, :size]
    radius = np.hypot(x + .5 - size / 2, y + .5 - size / 2)
    t = radius * np.sqrt(2) / size * (len(rgb) - 1)
    i = np.floor(t).astype(int)
    a = (t - i)[..., None]
    expected = np.rint(rgb[i] * (1 - a) + rgb[i + 1] * a).astype(np.uint8)
    actual = _native.rasterize(rgb, size)
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(actual, actual[::-1, :, :])
    np.testing.assert_array_equal(actual, actual[:, ::-1, :])


def test_native_concurrent_frames_are_independent():
    colors = [radial_profile(Parameters(wavelength=w * 1e-9))[2] for w in (405, 532, 589.3, 632.8)]
    expected = [_native.rasterize(c) for c in colors]
    with ThreadPoolExecutor(max_workers=4) as pool:
        actual = list(pool.map(_native.rasterize, colors))
    for a, e in zip(actual, expected):
        np.testing.assert_array_equal(a, e)


@pytest.mark.parametrize("mode", ["mono", "white"])
def test_quadrant_mirroring_preserves_every_full_resolution_pixel(mode):
    _, _, rgb = radial_profile(Parameters(mode=mode))
    full = _native.rasterize(rgb)
    quarter = _native.rasterize(rgb, 1024, quadrant=True)
    bottom = np.concatenate([quarter[:, ::-1], quarter], axis=1)
    restored = np.concatenate([bottom[::-1], bottom], axis=0)
    np.testing.assert_array_equal(restored, full)


def test_native_boundary_validation():
    with pytest.raises(ValueError):
        _native.rasterize(np.zeros((8, 4), dtype=np.uint8))
    with pytest.raises(ValueError):
        _native.rasterize(np.zeros((8, 3), dtype=np.uint8), 99999)
    with pytest.raises(TypeError):
        _native.rasterize(np.zeros((8, 3), dtype=float))
    with pytest.raises(TypeError):
        _native.rasterize(np.zeros((16, 3), dtype=np.uint8)[::2])
    with pytest.raises(ValueError):
        _native.integrate_spectrum(np.array([0.]), np.array([0., 1.]), np.ones((2, 3)), 1.)
    with pytest.raises(ValueError):
        _native.integrate_spectrum(np.array([0.]), np.array([1., 2.]), np.ones((3, 3)), 1.)

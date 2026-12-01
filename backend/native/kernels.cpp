// Compute-only kernels. Python owns physical parameters, CIE coefficients and fitting.
// No fast-math: preserve phase accuracy, clipping and round-to-even pixel conversion.
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace py = pybind11;
constexpr double pi = 3.141592653589793238462643383279502884;
using Doubles = py::array_t<double, py::array::c_style>;
using Bytes = py::array_t<std::uint8_t, py::array::c_style>;

// Each radial sample: integrate I(lambda)*CIE(lambda), with trapezoidal weights
// already included in cmf. Return linear XYZ, normalized by the illuminant's Y.
Doubles integrate_spectrum(Doubles opd, Doubles wavelengths, Doubles cmf, double visibility) {
    if (opd.ndim() != 1 || wavelengths.ndim() != 1 || cmf.ndim() != 2 ||
        cmf.shape(0) != wavelengths.size() || cmf.shape(1) != 3 || wavelengths.size() < 2 ||
        !std::isfinite(visibility) || visibility < 0 || visibility > 1)
        throw std::invalid_argument("Invalid spectral kernel input shapes or visibility");
    const auto count = opd.size(), bands = wavelengths.size();
    const double *delta = opd.data(), *lambda = wavelengths.data(), *weights = cmf.data();
    double norm = 0;
    std::vector<double> frequency(bands);
    for (py::ssize_t j = 0; j < bands; ++j) {
        if (!std::isfinite(lambda[j]) || lambda[j] <= 0)
            throw std::invalid_argument("Wavelengths must be positive and finite");
        frequency[j] = 2 * pi / lambda[j];
        for (int c = 0; c < 3; ++c)
            if (!std::isfinite(weights[j * 3 + c]))
                throw std::invalid_argument("Color weights must be finite");
        norm += weights[j * 3 + 1];
    }
    if (!(norm > 0)) throw std::invalid_argument("Positive illuminant normalization required");
    for (py::ssize_t i = 0; i < count; ++i)
        if (!std::isfinite(delta[i])) throw std::invalid_argument("Optical path must be finite");
    Doubles output({count, py::ssize_t(3)});
    double *xyz = output.mutable_data();
    {
        py::gil_scoped_release release;
        for (py::ssize_t i = 0; i < count; ++i) {
            double x = 0, y = 0, z = 0;
            for (py::ssize_t j = 0; j < bands; ++j) {
                const double light = (1 - visibility * std::cos(delta[i] * frequency[j])) * .5;
                x += light * weights[j * 3];
                y += light * weights[j * 3 + 1];
                z += light * weights[j * 3 + 2];
            }
            xyz[i * 3] = x / norm;
            xyz[i * 3 + 1] = y / norm;
            xyz[i * 3 + 2] = z / norm;
        }
    }
    return output;
}

struct RadialMap {
    std::vector<std::uint32_t> index;
    std::vector<double> fraction;
    RadialMap(int size, int count, bool quadrant = false)
        : index((quadrant ? size / 2 : size) * (quadrant ? size / 2 : size)), fraction(index.size()) {
        // r / (sqrt(2)*extent) is independent of physical field extent.
        const double scale = std::sqrt(2.) * (count - 1) / size;
        const int side = quadrant ? size / 2 : size;
        const double origin = quadrant ? .5 : .5 - size * .5;
        for (int y = 0; y < side; ++y) for (int x = 0; x < side; ++x) {
            const double dx = x + origin, dy = y + origin;
            const double t = std::sqrt(dx * dx + dy * dy) * scale;
            const auto i = std::min(static_cast<int>(t), count - 2);
            const auto offset = y * side + x;
            index[offset] = i;
            fraction[offset] = t - i;
        }
    }
};

Bytes rasterize(Bytes rgb, int size, bool quadrant) {
    if (rgb.ndim() != 2 || rgb.shape(1) != 3 || rgb.shape(0) < 2 || rgb.shape(0) > 65537 ||
        size < 2 || size > 2048 || (quadrant && size % 2))
        throw std::invalid_argument("Expected 2..65537 RGB samples and image size 2..2048");
    const auto count = static_cast<int>(rgb.shape(0));
    const auto *source = rgb.data();
    const auto side = quadrant ? size / 2 : size;
    Bytes output({py::ssize_t(side), py::ssize_t(side), py::ssize_t(3)});
    auto *pixels = output.mutable_data();
    {
        py::gil_scoped_release release;
        // Thread-safe initialization; map is immutable, all frame buffers are per call.
        static const RadialMap standard(1024, 8193);
        static const RadialMap quarter(1024, 8193, true);
        const auto render = [&](const RadialMap &map) {
            for (int p = 0; p < side * side; ++p) {
                const auto i = map.index[p] * 3;
                const double a = map.fraction[p];
                for (int c = 0; c < 3; ++c)
                    pixels[p * 3 + c] = static_cast<std::uint8_t>(
                        std::nearbyint(source[i + c] * (1 - a) + source[i + 3 + c] * a));
            }
        };
        if (size == 1024 && count == 8193) render(quadrant ? quarter : standard);
        else render(RadialMap(size, count, quadrant));
    }
    return output;
}

PYBIND11_MODULE(_native, m) {
    m.doc() = "NewtonLab C++17 compute kernels (GIL released during numeric work)";
    m.def("integrate_spectrum", &integrate_spectrum, py::arg("opd").noconvert(),
          py::arg("wavelengths").noconvert(), py::arg("cmf").noconvert(), py::arg("visibility"));
    m.def("rasterize", &rasterize, py::arg("rgb").noconvert(), py::arg("size") = 1024, py::arg("quadrant") = false);
}

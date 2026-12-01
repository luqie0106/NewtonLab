"""The only production communication channel is pywebview's JS–Python bridge."""
import base64
import csv
import io
import json
from pathlib import Path

from .physics.model import Parameters, point, validation
from .physics.measurement import auto_measure, fit, measure
from .physics.render import render


class Api:
    def simulate(self, parameters):
        return render(Parameters(**parameters))

    def inspect_point(self, parameters, radius):
        return point(Parameters(**parameters), radius)

    def measure(self, parameters, radius, order, noise_um):
        return measure(Parameters(**parameters), radius, order, noise_um)

    def auto_measure(self, parameters, noise_um):
        return auto_measure(Parameters(**parameters), noise_um)

    def fit(self, parameters, rows, target):
        return fit(Parameters(**parameters), rows, target)

    def validate(self):
        return validation()

    def export_file(self, name, content):
        import webview
        extension = Path(name).suffix.lower()
        if extension not in (".png", ".json", ".csv") or Path(name).name != name:
            raise ValueError("Unsupported export filename")
        paths = webview.windows[0].create_file_dialog(webview.FileDialog.SAVE, save_filename=name)
        if not paths:
            return False
        target = Path(paths if isinstance(paths, str) else paths[0])
        if extension == ".png":
            header, encoded = content.split(",", 1)
            if header != "data:image/png;base64":
                raise ValueError("Expected PNG data URL")
            target.write_bytes(base64.b64decode(encoded, validate=True))
        else:
            target.write_text(content, encoding="utf-8-sig" if extension == ".csv" else "utf-8")
        return True


def measurement_csv(rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["order", "left_m", "right_m", "diameter_m", "diameter_squared_m2", "source", "parameters_SI"])
    for r in rows:
        writer.writerow([r["order"], r["left"], r["right"], r["diameter"], r["diameterSquared"], r["source"], json.dumps(r["parameters"])])
    return stream.getvalue()

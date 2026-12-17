"""Build the independent external-circuit PM_FWX_01 kit from the saved example.

Run in Studio's Python environment. Only the two generated scripts run in AEDT.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from benchmark_winding_field import TRANSFORMER, load_design
from planar_magnetics_foil_validation import export_foil_kit


def build(parent, drive="S1"):
    d = load_design(TRANSFORMER)
    grade = json.loads(TRANSFORMER.read_text(encoding="utf-8"))["coil"]["material"]
    return export_foil_kit(parent, d.geometry, d.plan, d.stack, core=d.core,
                           frequency_hz=500000., temp_C=100., drive=drive, peak_A=1.,
                           mat=d.material, material_grade=grade, gap_mm=d.gap_mm,
                           t_adh_um=d.adhesive_um)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Parent folder for the new case")
    parser.add_argument("--drive", choices=("S1", "P1"), default="S1")
    options = parser.parse_args()
    print(build(options.directory, options.drive)["output_dir"])

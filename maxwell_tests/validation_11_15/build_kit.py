"""Rebuild the ready-to-extract AEDT kit from the repository. Python 3."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
KIT = "PM_FWX_01_11_15"
EXTRA = {
    "02_read_foil_results_retry.py": "foil_circuit",
    "03_probe_foil_J.py": "foil_circuit",
    "09_check_foil_diffusion.py": "foil_circuit",
    "pcb_lib/_measure.py": "native_pair",
    "pcb_lib/_pair.py": "native_pair",
    "pcb_lib/_r2_geometry.py": "aphi_2026",
    "pcb_lib/_read_matrix.py": "aphi_2026",
}
FILES = [
    "11_build_air_RZ.py", "12_build_closed_RZ.py", "13_build_closed_3D.py",
    "14_build_ER_3D.py", "15_build_PCB_3D.py", "16_read_active.py",
    "17_probe_rings_3D.py", "campaign_driver.py", "evaluate.py", "rz_build.py",
    "rz_read.py", "rings_build.py", "rings_read.py", "pcb_build.py",
    "rings_lib/__init__.py", "rings_lib/er.py", "rings_lib/circuit.py",
    "settings.json", "reference.json", "studio.json", "studio_7_28_1.json", "README.md",
]


def build(dest):
    paths = {name: ROOT / name for name in FILES}
    for name, folder in EXTRA.items():
        paths[name] = ROOT.parent / folder / Path(name).name
    with zipfile.ZipFile(dest, "w") as z:
        for name, path in sorted(paths.items()):
            member = zipfile.ZipInfo(KIT + "/" + name, (2026,12,18,0,0,0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            z.writestr(member, path.read_bytes(), zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(dest) as z:
        if z.testzip() is not None or len(z.namelist()) != len(paths):
            raise RuntimeError("Corrupt campaign kit")


if __name__ == "__main__":
    build(ROOT / (KIT+".zip"))

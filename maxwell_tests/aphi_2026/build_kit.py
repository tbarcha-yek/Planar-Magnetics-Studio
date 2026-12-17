"""Rebuild the portable launchers with Python 3 from the repository."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "PM_FWX_01_APhi_2026.zip"
FILES = ("01_build_B_boundary.py", "02_build_C_pads.py", "03_export_active.py", "04_check_C_saved.py",
         "05_build_C4_open.py", "06_build_C1_single.py", "07_build_C0_control.py", "08_check_C1_contacts.py",
         "09_build_C2_caps.py", "10_build_C2R_swap.py", "11_build_C2P_pins.py", "12_export_C2P.py",
         "13_check_C2P_currents.py", "14_check_C2P_voltage.py", "_caps.py",
         "_case.py", "_boundary.py", "_r2_geometry.py", "_pads.py",
         "_export.py", "_read_matrix.py", "_parallel.py", "_zones.py", "README.md")


def layout_helpers():
    """Bundle the EDB definitions without the old fixture or four-drive runner."""
    src = (HERE.parent / "pm_fwx_01_pad_ports.py").read_text(encoding="utf-8")
    prefix, cut, tail = src.partition("def build_core_and_region(")
    _, start, layout = tail.partition("import math\n")
    helpers, end, _ = layout.partition("def _pad_clone(")
    if not (cut and start and end and "def _pad_set_drives(" in helpers):
        raise ValueError("Unexpected pad-port export format. Check EDB helper boundaries.")
    code = ("# -*- coding: utf-8 -*-\n# EDB data and helpers from pm_fwx_01_pad_ports.py\n"
            + prefix[prefix.index("LEGACY_BARREL_CONTACTS ="):] + start + helpers.rstrip() + "\n")
    compile(code, "_layout.inc", "exec")
    if ".Analyze" in code or "ScriptEnv" in code:
        raise ValueError("Unexpected launcher in EDB helpers.")
    return code.encode("utf-8")


def build(path=ARCHIVE):
    with ZipFile(path, "w") as kit:
        for name in FILES + ("_layout.inc",):
            data = (layout_helpers() if name == "_layout.inc"
                    else (HERE / name).read_text(encoding="utf-8").encode("utf-8"))
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            kit.writestr(entry, data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()

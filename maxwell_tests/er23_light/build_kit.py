"""Build the portable, deterministic ER23 lighter mesh kit from repository sources."""
from pathlib import Path
import io
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
SHARED = ROOT.parent / "er23_phase2b"
OUTPUT = ROOT / "PM_ER23_Light.zip"
PREFIX = "ER23Light/"
LOCAL = """START_HERE.txt GUIDE.md PREVIEW_R1.py RUN_R1.py PREVIEW_R2.py RUN_R2.py
PREVIEW_R3.py RUN_R3.py READ_ACTIVE.py COMPARE.py engine.py mesh.py report.py""".split()
COMMON = """checks.py core.py storage.py tables.py maxwell.py matrix_reader.py
regions.py sharing.py excitation.json references.json""".split()
FILES = LOCAL + ["shared/" + n for n in COMMON]


def source(name):
    path = SHARED / name.split("/")[1] if name.startswith("shared/") else ROOT / name
    return path.read_bytes().replace(b"\r\n", b"\n")


def build():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in FILES:
            entry = zipfile.ZipInfo(PREFIX + name, (2026, 12, 21, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, source(name), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()


def check():
    with zipfile.ZipFile(OUTPUT) as z:
        if z.testzip() or z.namelist() != [PREFIX + n for n in FILES]:
            raise ValueError("Incorrect ZIP contents")
        for name in FILES:
            if z.read(PREFIX + name) != source(name):
                raise ValueError("Rebuild the ZIP after changing " + name)
    print("Verified", len(FILES), "entries in", OUTPUT.name)


if __name__ == "__main__":
    if not sys.argv[1:]:
        OUTPUT.write_bytes(build())
    elif sys.argv[1:] != ["--check"]:
        raise SystemExit("Usage: python build_kit.py [--check]")
    check()

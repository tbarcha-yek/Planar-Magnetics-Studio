"""Package only the standalone, native AEDT scripts, data and operator notes."""
from pathlib import Path
import io
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "PM_ER23_Phase2B.zip"
FILES = """START_HERE.txt GUIDE.md RUN_ER23.py BUILD_ONLY.py RUN_REFINED.py READ_ACTIVE.py
engine.py storage.py checks.py tables.py core.py maxwell.py matrix_reader.py
regions.py sharing.py excitation.json references.json""".split()


def build():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in FILES:
            entry = zipfile.ZipInfo("PM2B/"+name, (2026,12,20,0,0,0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
            z.writestr(entry, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()


def check():
    with zipfile.ZipFile(OUTPUT) as z:
        if z.testzip() or z.namelist() != ["PM2B/"+n for n in FILES]:
            raise ValueError("Invalid ZIP entries")
        for name in FILES:
            if z.read("PM2B/"+name) != (ROOT/name).read_bytes().replace(b"\r\n",b"\n"):
                raise ValueError("Rebuild the ZIP after changing "+name)
    print("Verified",len(FILES),"entries in",OUTPUT.name)


if __name__ == "__main__":
    if sys.argv[1:] == []:
        OUTPUT.write_bytes(build())
    elif sys.argv[1:] != ["--check"]:
        raise SystemExit("Usage: python build_kit.py [--check]")
    check()

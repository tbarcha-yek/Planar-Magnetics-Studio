"""Rebuild the native Maxwell comparison kit with Python 3."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "PM_FWX_01_Native_Maxwell.zip"
FILES = ("15_build_native_pair.py", "16_compare_native_pair.py", "17_export_native_layers.py",
         "_pair.py", "_measure.py", "README.md", "LAYERS.md")
SHARED = ("_r2_geometry.py", "_read_matrix.py")


def build(target=ARCHIVE):
    with ZipFile(target, "w") as archive:
        for name in FILES + SHARED:
            source = HERE if name in FILES else HERE.parent / "aphi_2026"
            content = (source / name).read_text(encoding="utf-8")
            if name.endswith(".py"):
                compile(content, name, "exec")
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content.encode("utf-8"), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()

"""Build the self-contained validation ZIP and its standalone HTML guide."""
import ast
import json
from pathlib import Path
import runpy
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from guide import render

HERE = Path(__file__).resolve().parent
FILES = ["README.md", "settings.json", "catalog.json", "01_build_next.py",
         "02_read_active.py", "03_build_selected.py", "04_run_overnight.py",
         "05_run_followups.py", "06_run_mesh_study.py", "campaign.py",
         "native.py", "native_fields.py", "score.py", "crosscheck.py"]


def build(destination):
    c = runpy.run_path(str(HERE / "campaign.py"))
    book = c["BOOK"]
    assert len(book["cases"]) == 8 and len(book["screen"]) == 9
    assert sum(len(x["drives"]) for x in book["cases"].values()) == 43
    files = {name: (HERE / name).read_bytes() for name in FILES}
    assert json.loads(files["settings.json"]) == dict(series="A",passes=12,case="X01",drive="P")
    for code, case in book["cases"].items():
        c["geometry"](c["request"](code, "P" if code!="X05" else "MIX", "A", 12))
        for item in ["studio.json","geometry.py"]:
            name = "cases/"+code+"/"+item
            files[name] = (HERE / name).read_bytes()
    files["START_HERE.html"] = render(book).encode("utf-8")
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "PM_Extreme_Validation_r4.zip"
    for name, content in files.items():
        if name.endswith(".py"):
            tree = ast.parse(content, filename=name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute):
                    assert node.attr not in ("Solve","AnalyzeSetup","SimulateAll","CloseProject")
                    if node.attr in ("Analyze","AnalyzeAll","CloseProjectNoForce"):
                        assert name == "04_run_overnight.py"
    with ZipFile(path,"w") as z:
        for name, content in sorted(files.items()):
            info = ZipInfo("PM_Extreme/"+name, date_time=(2026,12,19,0,0,0))
            info.external_attr = 0o100644 << 16
            z.writestr(info,content,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(path) as z:
        assert z.testzip() is None and len(z.namelist()) == len(files)
        assert all(z.read("PM_Extreme/"+name) == value for name,value in files.items())
    (destination / "PM_Extreme_Guide_r4.html").write_bytes(files["START_HERE.html"])
    patch = destination / "PM_Extreme_Update_r4.zip"
    with ZipFile(patch,"w") as z:
        for name in ("04_run_overnight.py","campaign.py","native.py","README.md","START_HERE.html"):
            info = ZipInfo(name, date_time=(2026,12,19,0,0,0))
            info.external_attr = 0o100644 << 16
            z.writestr(info,files[name],compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(patch) as z:
        assert z.testzip() is None and all(z.read(name)==files[name] for name in z.namelist())
    print(path,len(files),"files",patch)


if __name__=="__main__":
    import sys
    build(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"dist")

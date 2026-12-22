# Maxwell ER23 Light · R1–R3

[Self-contained kit](PM_ER23_Light.zip) · [Quick start](START_HERE.txt) · [Study guide](GUIDE.md)

Use **PREVIEW_R1.py** first in licensed AEDT 2026 R1.4 to inspect only the initial mesh. **RUN_R1.py** starts one complete X01_FIX analysis. Each R2 or R3 launcher is independent. The study tests interior refinement, followed by local depth operations on L04 and then L03 plus L04. It keeps the same eight fixed peak currents, 500 kHz, 100 °C and 12 passes as the [original closed-ring benchmark](../er23_phase2b/).

The ZIP contains all native scripts and frozen numerical inputs. No prior results are needed. COMPARE.py can use a local original base reports.zip. The optional base archive and any generated projects or measurements stay outside version control.

## Build and verify

From this folder in a complete repository checkout, run the following commands with CPython 3. The release builder copies the common Phase 2B modules unchanged into the archive's shared folder. The repository launchers use the neighboring source folder directly. The ZIP does not depend on that source folder.

```
python build_kit.py
python build_kit.py --check
python -m unittest -v test_light
```

The tests extract the actual release archive and use synthetic Maxwell responses to check launchers, unchanged model construction, mesh requests, readback, report comparison and recovery. They do not run a licensed solver. Verify native call support, resource use and layer coverage in the target AEDT installation.

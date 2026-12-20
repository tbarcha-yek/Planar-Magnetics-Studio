# Maxwell 3D ER23 ring benchmark · Phase 2B

[Download the complete standalone ZIP](https://raw.githubusercontent.com/tbarcha-yek/Planar-Magnetics-Studio/main/maxwell_tests/er23_phase2b/PM_ER23_Phase2B.zip) · [Start here](START_HERE.txt) · [Model and interpretation](GUIDE.md)

This benchmark isolates the ER return and the division of current between parallel foils. It keeps the continuous rings used in experiment 08. The 09 and 10 PCB results are independent. Leave any running campaign undisturbed and wait for its launcher to exit before using the same workstation.

1. Extract the ZIP to a short writable local path. Keep the PM2B folder together and separate from PM06.
2. In a dedicated licensed AEDT 2026 R1.4 session, use the same beta refinement option as 08. Select **Tools → Run Script → RUN_ER23.py**. This starts the base queue immediately.
3. Read `runs/base/overview.txt` and `runs/base/status.csv`. The compact results are in `runs/base/reports.zip`.

The package includes native IronPython scripts and frozen inputs. It needs no prior AEDT project, external Python packages, Studio installation or Elmer installation. Two prescribed-current jobs measure each case's 8×8 impedance. Two new field solves replay the equal-voltage split from those Maxwell matrices. A failed sharing check can add one correction per case. The optional refined queue is separate.

No Maxwell measurements, generated fields, or user project files are included. The frozen numerical comparisons are the Elmer Phase 2B grid D and Studio v7.30.0 Fine ring predictions. The native setup and reader are adapted from the [Extreme campaign](../extreme/). Only a live AEDT run can verify the desktop API and solver behavior.

## Repository checks

With CPython 3.10 or newer, from this directory run

```sh
python -B -m unittest discover -v
python build_kit.py --check
```

The tests use a simulated desktop and synthetic measurement data. To rebuild the distribution, run `python build_kit.py`. The allowlist keeps projects, results and offline tests out of the user ZIP.

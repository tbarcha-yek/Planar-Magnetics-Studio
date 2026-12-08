# Planar Magnetics Studio 7.3.0

## Run the desktop app

Extract the entire folder. Keep the three Python modules and two JSON catalogs together.

On Windows, open a terminal in the extracted folder. With Python and Tk installed, run

```powershell
py -m pip install numpy matplotlib scipy
py planar_magnetics_studio.py
```

On Linux or macOS, use `python3` in place of `py`. On Linux, install the distribution's Tk package if `python3 -m tkinter` cannot open a window. SciPy accelerates the sheet-resistance solver. A NumPy solver is available when SciPy is absent.

## Reproduce the audit example

Choose **Load settings** on the Coil screen and open `ER23_5T_2T_example.json`. Advance through Windings and Stackup to Design review. This example uses a 5-turn primary and a 2-turn secondary with two copper layers in parallel per secondary turn. Its nine-layer stack alternates primary and secondary copper. The saved file uses the v7.2 settings format.

For the operating point in the audit, enter 28 V, 1.286 µs, 350 kHz, 25 °C, 2 A primary RMS, 5 A secondary RMS and a 3D AC factor of 1.00. Analysis dialogs use the geometry and stack of the design that opened them. **Copy results** copies the report, including tab-separated data, for use in a spreadsheet.

Run the included headless regression suite from the same directory

```powershell
py -m unittest -v test_regressions
```

The plotting CLI remains available through `planar_magnetics_toolkit.py --help`. Its default margins now match the GUI. The operating-point 3D AC factor defaults to 1.00. Set it to 1.25 to reproduce the previous correction for designs that used it.

## Contents

| File | Purpose |
| --- | --- |
| planar_magnetics_studio.py | Launch the four-stage design application |
| planar_magnetics_toolkit.py | Geometry, numerical models, rendering and CAD/solver exports |
| planar_magnetics_dialogs.py | Analysis windows and export forms |
| planar_magnetics_cores.json | Core assemblies, geometries and catalog data |
| planar_magnetics_materials.json | Ferrite material properties and loss data |
| ER23_5T_2T_example.json | Reproducible design used in the audit |
| test_regressions.py | Numerical, geometry and settings regression checks |

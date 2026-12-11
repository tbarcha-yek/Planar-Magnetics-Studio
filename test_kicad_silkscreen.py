"""Read both printable silhouettes from the actual KiCad exporters."""
import math
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np

import planar_magnetics_toolkit as pm


class KiCadSilkscreenTests(unittest.TestCase):
    def test_numeric_faces_and_clearances(self):
        base = Path(pm.__file__).resolve().parent
        cores = pm.load_core_library(base / "planar_magnetics_cores.json")
        core = pm.core_from_json(cores["ER23/3.6/13"])
        copper = dict(cu_weight="2 oz", dielectric_mm=.127, er=3.4, tan_d=.002)
        w = pm.Winding
        cases = [
            ([w("P1", "primary", 1)], ["P1"], pm.Margins()),
            ([w("P1", "primary", 1)], ["P1"], pm.Margins(vias_per_site=1)),
            ([w("P1", "primary", 1), w("S1", "secondary", 1)], ["P1", "S1"], pm.Margins()),
            ([w("P1", "primary", 5), w("S1", "secondary", 3)], ["P1"]*5 + ["S1"]*3,
             pm.Margins(cu2cu=.6)),
        ]
        text = re.compile(r'\(gr_text "(\d+)" \(at ([-.\d]+) ([-.\d]+)\) \(layer "([FB]).SilkS"\)'
                          r'[^\n]*\n\s*\(effects \(font [^\n]*?\(thickness 0.12\)\)( \(justify mirror\))?\)\)')
        dot = re.compile(r'\(gr_circle \(center ([-.\d]+) ([-.\d]+)\) [^\n]*?\(layer "([FB]).SilkS"')
        with tempfile.TemporaryDirectory() as folder:
            for windings, layers, margins in cases:
                d = pm.derive(core, margins)
                plan = pm.WindingPlan("inductor" if len(windings) == 1 else "transformer", windings)
                stack = pm.Stackup(layers, **copper)
                _, sites, meta = pm.assemble_stack3d(d, plan, stack)
                for probe in (False, True):
                    with self.subTest(layers=layers, probe=probe):
                        path = Path(folder) / "case.kicad_pcb"
                        exporter = pm.export_kicad_testboard if probe else pm.export_kicad
                        exporter(str(path), d, plan, stack)
                        board = path.read_text()
                        g = pm.pcb_geometry(d, meta, 3.0 if probe else 1.5)
                        surfaces = []
                        for fill in re.findall(r'^    \(filled_polygon \(layer "[FB]\.Cu"\) \(pts (.*)\)\)$', board, re.M):
                            vertices = re.findall(r'\(xy ([-.\d]+) ([-.\d]+)\)', fill)
                            xy = np.asarray(vertices, dtype=float)
                            xy[:, 1] *= -1  # Convert board Y to model Y.
                            surfaces.append(xy)
                        anchors, lands = [], []
                        probe_pads = {int(pin): np.array([float(x), float(y)])
                                      for pin, x, y in re.findall(
                                          r'\(pad "(\d+)" thru_hole circle \(at ([-.\d]+) ([-.\d]+)\) \(size 2\.3 2\.3\)',
                                          board)}
                        self.assertEqual(board.count("(gr_text "), 2*len(sites))
                        self.assertEqual(len(dot.findall(board)), 2*len(windings))
                        for pin, site in enumerate(sites, 1):
                            angle = math.radians(site.angle_deg)
                            external = probe and site.kind != "link"
                            center = (probe_pads[pin] if external else
                                      meta["via_ring_r"] * np.array([math.cos(angle), -math.sin(angle)]))
                            anchors.append(center)
                            if external:
                                lands.append((center, 1.15))
                            else:
                                lands.extend((np.array([x, -y]), r+.175)
                                             for x, y, r in pm._site_barrels(d, site.angle_deg))

                        front = {}
                        for face in ("F", "B"):
                            marks = {}
                            for pin, x, y, side, mirrored in text.findall(board):
                                if side == face:
                                    self.assertEqual(bool(mirrored), face == "B")
                                    radius = math.hypot(.381*len(pin)+.101, .680)
                                    marks[("text", int(pin))] = ((float(x), float(y)), radius)
                            for x, y, side in dot.findall(board):
                                if side == face:
                                    point = (float(x), float(y))
                                    idx = int(np.argmin(np.linalg.norm(anchors-np.array(point), axis=1)))
                                    self.assertEqual(sites[idx].kind, "in")
                                    marks[("dot", idx+1)] = (point, .35)
                            expected = {("text", n) for n in range(1, len(sites)+1)}
                            expected.update(("dot", n) for n, site in enumerate(sites, 1) if site.kind == "in")
                            self.assertEqual(set(marks), expected)
                            if face == "B":
                                self.assertEqual(marks, front)
                                continue
                            front = marks
                            numbers = {pin: pos for (kind, pin), (pos, _) in marks.items() if kind == "text"}
                            for (kind, pin), (position, _) in marks.items():
                                if kind == "dot":
                                    self.assertEqual(min(numbers, key=lambda n: math.dist(position, numbers[n])), pin)
                            occupied = []
                            for (_, pin), (point, radius) in marks.items():
                                self.assertEqual(int(np.argmin(np.linalg.norm(anchors-np.array(point), axis=1)))+1, pin)
                                edge = min(g["half"]-max(map(abs, point)),
                                           math.hypot(*point)-g["hole_r"],
                                           -pm._point_slot_distance(g, [point])[0][0])
                                self.assertGreater(edge-radius, .199)
                                model_point = np.array([[point[0], -point[1]]])
                                for surface in surfaces:
                                    foil_gap = pm._distances_to_polygon(model_point, surface)[0] - radius
                                    self.assertGreater(foil_gap, .049)
                                for center, size in lands+occupied:
                                    self.assertGreater(math.dist(center, point)-size-radius, .199)
                                occupied.append((point, radius))


    def test_compact_er11_keeps_all_eight_pin_numbers(self):
        cores = pm.load_core_library(Path(pm.__file__).with_name("planar_magnetics_cores.json"))
        d = pm.derive(pm.core_from_json(cores["ER11/2.5/6"]),
                      pm.Margins(via_area_dia=.9, via_drill_mm=.35, vias_per_site=1, cu2cu=.3))
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 4),
                                              pm.Winding("S1", "secondary", 2)])
        stack = pm.Stackup(["P1"]*4 + ["S1"]*2, cu_weight="2 oz", dielectric_mm=.127, er=3.4, tan_d=.002)
        with tempfile.TemporaryDirectory() as folder:
            for exporter in (pm.export_kicad, pm.export_kicad_testboard):
                with self.subTest(exporter=exporter.__name__):
                    path = Path(folder) / "compact.kicad_pcb"
                    exporter(str(path), d, plan, stack)
                    labels = re.findall(r'\(gr_text "(\d+)"', path.read_text())
                    self.assertCountEqual(labels, [str(n) for n in range(1, 9)]*2)


if __name__ == "__main__":
    unittest.main()

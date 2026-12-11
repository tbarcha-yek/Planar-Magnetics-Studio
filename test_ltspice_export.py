"""LTspice export checks. Run with python -m unittest discover.

The exported schematics are read back with the small reader below, which
knows only the published file keywords and the pin positions of LTspice's
stock symbols (typed in here, not taken from the exporter). Nets come from
the drawn wires and pins alone, so a part that is placed a grid step off or
turned the wrong way fails. The values found on the drawing are then compared
with what the analysis functions return. The capacitor network is also held
against the field energy of the stack, worked out here in closed form for
linear voltage ramps: the adjacent plates, the sheets with one sheet between
them, and every sheet against a floating core. The first resonance is held
against the natural frequencies of the drawn inductors and capacitors, found
here in node voltages. LTspice itself is not run.
"""
import math
import os
import re
import tempfile
import unittest

import numpy as np

import planar_magnetics_toolkit as tk

# pin A, pin B of the stock symbols in their own frame (LTspice lib/sym)
STOCK_PINS = {"res": ((16, 16), (16, 96)), "ind": ((16, 16), (16, 96)),
              "ind2": ((16, 16), (16, 96)), "cap": ((16, 0), (16, 64)),
              "voltage": ((0, 16), (0, 96))}
SUFFIX = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9}


def placed(x, y, orient, px, py):
    return {"R0": (x + px, y + py), "R90": (x - py, y + px), "M0": (x - px, y + py)}[orient]


def spice_number(text):
    m = re.fullmatch(r"([-+]?[0-9]*\.?[0-9]+(?:e[-+]?[0-9]+)?)(meg|[fpnumkg])?", text.strip().lower())
    if not m:
        raise ValueError("not a SPICE number: %r" % text)
    return float(m.group(1)) * SUFFIX.get(m.group(2), 1.0)


def lines_of(path):
    with open(path, "rb") as fh:
        text = fh.read().decode("ascii")               # raises on anything else
    assert "\n" not in text.replace("\r\n", ""), "bare line feed in %s" % path
    assert "\r" not in text.replace("\r\n", ""), "bare carriage return in %s" % path
    assert "\t" not in text
    return text.split("\r\n")


def read_symbol(path):
    sym = {"type": None, "pins": [], "lines": 0, "texts": [], "window": None}
    for ln in lines_of(path):
        t = ln.split()
        if not t:
            continue
        if t[0] == "SymbolType":
            sym["type"] = t[1]
        elif t[0] == "PIN":
            sym["pins"].append({"xy": (int(t[1]), int(t[2])), "label": t[3]})
        elif t[:2] == ["PINATTR", "PinName"]:
            sym["pins"][-1]["name"] = t[2]
        elif t[:2] == ["PINATTR", "SpiceOrder"]:
            sym["pins"][-1]["order"] = int(t[2])
        elif t[0] == "LINE":
            sym["lines"] += 1
        elif t[0] == "TEXT":
            sym["texts"].append(" ".join(t[5:]))
        elif t[0] == "WINDOW":
            sym["window"] = t[1:]
        elif t[0] not in ("Version", "CIRCLE"):
            raise ValueError("unexpected symbol keyword %r" % t[0])
    return sym


def read_schematic(path):
    """Parts with the nets their pins touch, straight from the geometry."""
    folder = os.path.dirname(path)
    rows = lines_of(path)
    wires, flags, ports, parts, texts, graphics = [], [], [], [], [], []
    for ln in rows[2:]:
        t = ln.split()
        if not t:
            continue
        if t[0] == "WIRE":
            wires.append(tuple(map(int, t[1:5])))
        elif t[0] == "FLAG":
            flags.append((int(t[1]), int(t[2]), t[3]))
        elif t[0] == "IOPIN":
            ports.append((int(t[1]), int(t[2]), t[3]))
        elif t[0] == "SYMBOL":
            parts.append({"kind": t[1], "at": (int(t[2]), int(t[3])), "orient": t[4], "attr": {}, "windows": []})
        elif t[0] == "WINDOW":
            parts[-1]["windows"].append(t[1:])
        elif t[0] == "SYMATTR":
            parts[-1]["attr"][t[1]] = ln.split(None, 2)[2]
        elif t[0] == "TEXT":
            texts.append(ln.split(None, 5)[5])
        elif t[0] == "LINE":
            graphics.append(tuple(map(int, t[2:6])))
        else:
            raise ValueError("unexpected schematic keyword %r" % t[0])
    for p in parts:
        if p["kind"] in STOCK_PINS:
            table = [("A", STOCK_PINS[p["kind"]][0]), ("B", STOCK_PINS[p["kind"]][1])]
        else:
            table = [(q["name"], q["xy"]) for q in read_symbol(os.path.join(folder, p["kind"] + ".asy"))["pins"]]
        p["pins"] = [(n, placed(p["at"][0], p["at"][1], p["orient"], *xy)) for n, xy in table]

    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    problems = []
    for x1, y1, x2, y2 in wires:
        if x1 != x2 and y1 != y2:
            problems.append("diagonal wire %s" % ((x1, y1, x2, y2),))
        parent[find((x1, y1))] = find((x2, y2))
    ends = {w[:2] for w in wires} | {w[2:] for w in wires}
    marks = ends | {xy for p in parts for _, xy in p["pins"]} | {f[:2] for f in flags}
    for x, y in marks:
        if x % 16 or y % 16:
            problems.append("connection point %s is off the grid" % ((x, y),))
        find((x, y))
    for x1, y1, x2, y2 in wires:
        for px, py in marks:                                # nothing may sit inside a wire
            if (x1 == x2 == px and min(y1, y2) < py < max(y1, y2)) or \
                    (y1 == y2 == py and min(x1, x2) < px < max(x1, x2)):
                problems.append("point %s lies inside wire %s" % ((px, py), (x1, y1, x2, y2)))
    for p in parts:
        for name, xy in p["pins"]:
            if xy not in ends:
                problems.append("pin %s of %s touches no wire end" % (name, p["attr"].get("InstName")))
    named = {}
    for x, y, name in flags:                                # one label, one net
        root = find((x, y))
        if name in named:
            parent[root] = find(named[name])
        named[name] = (x, y)
    label = {}
    for x, y, name in flags:
        root = find((x, y))
        if label.setdefault(root, name) != name:
            problems.append("a net carries two names: %s and %s" % (label[root], name))
    for x, y, _ in ports:
        if (x, y) not in {f[:2] for f in flags}:
            problems.append("port without a label at %s" % ((x, y),))
    for p in parts:
        p["nets"] = [label.get(find(xy), "net%s" % (find(xy),)) for _, xy in p["pins"]]
        p["name"] = p["attr"].get("InstName")
    return {"version": rows[0], "sheet": rows[1], "parts": parts, "problems": problems,
            "flags": flags, "ports": ports, "graphics": graphics,
            "directives": [t[1:] for t in texts if t.startswith("!")],
            "comments": [t[1:] for t in texts if t.startswith(";")]}


class LtspiceExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        app = os.path.dirname(os.path.abspath(tk.__file__))
        library = tk.load_core_library(os.path.join(app, "planar_magnetics_cores.json"))
        models = tk.load_material_library(os.path.join(app, "planar_magnetics_materials.json"))
        entry = library["ER23/3.6/13"]
        cls.core = tk.core_from_json(entry)
        cls.mat = tk.mat_adapter(entry, models["3C95_simple"])
        cls.d = tk.derive(cls.core, tk.Margins())
        W = tk.Winding
        stack = lambda layers, turns=None: tk.Stackup(layers, "2 oz", 0.127, er=3.4, tan_d=0.002,
                                                      layer_turns=turns)
        cls.designs = {
            # the platform forward transformer: 5 T : 2 T x 3 sheets, 11 layers, ungapped
            "fwx": (tk.WindingPlan("transformer", [W("P1", "primary", 5, 1), W("S1", "secondary", 2, 3)]),
                    stack(["S1", "P1"] * 5 + ["S1"], [1, 1, 2, 2, 1, 3, 2, 4, 1, 5, 2]), 0.0),
            "three": (tk.WindingPlan("transformer", [W("P1", "primary", 4, 1), W("S1", "secondary", 2, 1),
                                                     W("S2", "secondary", 2, 2)]),
                      stack(["S2", "P1", "P1", "P1", "S1", "S1", "P1", "S2", "S2", "S2"],
                            [1, 2, 3, 4, 1, 2, 1, 1, 2, 2]), 0.2),
            # the primary sits between the two secondaries on every repeat
            "sandwich": (tk.WindingPlan("transformer", [W("P1", "primary", 3, 1), W("S1", "secondary", 3, 1),
                                                        W("S2", "secondary", 3, 1)]),
                         stack(["S1", "P1", "S2", "S2", "P1", "S1", "S1", "P1", "S2"]), 0.15),
            "four": (tk.WindingPlan("transformer", [W("P1", "primary", 2, 1), W("P2", "primary", 2, 1),
                                                    W("S1", "secondary", 2, 1), W("S2", "secondary", 2, 1)]),
                     stack(["P1", "S1", "P2", "S2", "S2", "P2", "S1", "P1"]), 0.1),
            "choke": (tk.WindingPlan("inductor", [W("P1", "primary", 3, 2)]), stack(["P1"] * 6), 0.3),
            # one turn facing one turn: a single interface
            "pair": (tk.WindingPlan("transformer", [W("P1", "primary", 1, 1), W("S1", "secondary", 1, 1)]),
                     stack(["P1", "S1"]), 0.0),
        }
        cls.done = {}
        cls.plates = {}

    def export(self, key, **options):
        tag = key + "".join("_%s" % v for v in options.values())
        if tag not in self.done:
            plan, stack, gap = self.designs[key]
            folder = os.path.join(self.tmp.name, tag, "part_" + key)
            result = tk.export_ltspice(folder, self.d, plan, stack, core=self.core, mat=self.mat,
                                       material_grade="3C95", gap_mm=gap, core_name="ER23/3.6/13",
                                       **options)
            result["sheet"] = read_schematic(os.path.join(folder, result["name"] + ".asc"))
            self.done[tag] = result
        return self.done[tag]

    def reference(self, key, temp_C=25.0, strays=True):
        """What the analysis windows report. strays=False is the adjacent
        plates alone, the capacitance model before v7.9.1."""
        plan, stack, gap = self.designs[key]
        a_l = tk.resolve_A_L_nH(self.mat, self.core, gap, 0.0)
        return {"plan": plan, "A_L": a_l * 1e-9,
                "coupling": tk.coupling(self.d, plan, stack, A_L_nH=a_l, gap_mm=0.0, core=self.core),
                "dcr": tk.winding_dcr(self.d, plan, stack, temp_C),
                "cap": tk.winding_capacitances(self.d, plan, stack,
                                               core=self.core if strays else None)}

    def close(self, got, want, places=6, what=""):
        """Agreement to the six digits the files carry."""
        self.assertLess(abs(got - want), 10 ** -(places - 1) * 0.5 * abs(want) + 1e-300,
                        "%s: drawing %.9g, analysis %.9g" % (what, got, want))

    # ------------------------------------------------------------- the files
    def test_folder_holds_five_plain_text_files(self):
        for key in self.designs:
            with self.subTest(design=key):
                result = self.export(key)
                name = result["name"]
                self.assertEqual(name, "part_" + key)
                self.assertEqual(sorted(os.listdir(result["folder"])),
                                 sorted([name + ".asc", name + ".asy", name + "_tb.asc",
                                         name + ".cir", "README.txt"]))
                for path in result["files"]:
                    rows = lines_of(path)                   # ASCII, CRLF, no tabs
                    self.assertEqual(rows[-1], "", "file must end with a line end")
                    if path.endswith((".asc", ".asy")):
                        self.assertEqual(rows[0], "Version 4")
                    if path.endswith(".asc"):
                        self.assertRegex(rows[1], r"^SHEET 1 \d+ \d+$")

    def test_schematics_connect_by_pin_position(self):
        for key in self.designs:
            for leakage, capacitance in (("inductors", "network"), ("coupling", "network"),
                                         ("inductors", "lumped"), ("coupling", "lumped")):
                with self.subTest(design=key, leakage=leakage, capacitance=capacitance):
                    result = self.export(key, leakage=leakage, capacitance=capacitance)
                    self.assertEqual(result["sheet"]["problems"], [])
                    bench = read_schematic(os.path.join(result["folder"], result["name"] + "_tb.asc"))
                    self.assertEqual(bench["problems"], [])
                    names = [p["name"] for p in result["sheet"]["parts"]]
                    self.assertEqual(len(names), len(set(names)))
                    at = [(p["kind"], p["at"], p["orient"]) for p in result["sheet"]["parts"]]
                    self.assertEqual(len(at), len(set(at)), "two parts on one spot")

    def test_right_column_is_the_mirror_image_of_the_left(self):
        """Upright parts on the secondary side are mirrored, so the labels
        LTspice places beside them fall on the side that was kept free."""
        for key in ("fwx", "four"):
            with self.subTest(design=key):
                sheet = self.export(key)["sheet"]
                parts = {p["name"]: p for p in sheet["parts"]}
                self.assertEqual(len(sheet["graphics"]), 2)             # the two core lines
                centre = sum(g[0] for g in sheet["graphics"]) / 2
                legs = [n for n in parts if n.startswith("Llk_")]
                self.assertEqual(bool(legs), key == "fwx")              # four windings: no star
                for prefix in ("R_", "Llk_", "L_", "C_") if legs else ("R_", "L_", "C_"):
                    a, b = parts[prefix + "P1"], parts[prefix + "S1"]
                    xa = sorted(x for _, (x, _) in a["pins"])
                    xb = sorted(2 * centre - x for _, (x, _) in b["pins"])
                    self.assertEqual(xa, xb, prefix)
                    self.assertEqual(sorted(y for _, (_, y) in a["pins"]),
                                     sorted(y for _, (_, y) in b["pins"]), prefix)
                for prefix in ("L_", "C_"):
                    self.assertEqual((parts[prefix + "P1"]["orient"], parts[prefix + "S1"]["orient"]),
                                     ("R0", "M0"), prefix)

    # ------------------------------------------------- values on the drawing
    def chains(self, sheet, plan):
        """Per winding: the series path IN -> R -> (Llk) -> L -> OUT, by nets."""
        parts = {p["name"]: p for p in sheet["parts"]}
        out = {}
        for w in plan.windings:
            n = w.name
            r, l = parts["R_" + n], parts["L_" + n]
            self.assertEqual(r["kind"], "res")
            self.assertIn(n + "_IN", r["nets"])
            inner = [x for x in r["nets"] if x != n + "_IN"][0]
            leak = parts.get("Llk_" + n)
            if leak is not None:
                self.assertEqual(leak["kind"], "ind")
                self.assertIn(inner, leak["nets"])
                inner = [x for x in leak["nets"] if x != inner][0]
            # pin A of the winding inductor (its phase dot) is the IN side
            self.assertEqual(l["nets"], [inner, n + "_OUT"], "winding %s: dot is not on the IN side" % n)
            out[n] = {"R": spice_number(r["attr"]["Value"]),
                      "Llk": spice_number(leak["attr"]["Value"]) if leak else 0.0,
                      "L": spice_number(l["attr"]["Value"]), "part": l}
        return out

    def drawn_inductance(self, sheet, plan):
        chains = self.chains(sheet, plan)
        names = [w.name for w in plan.windings]
        m = np.diag([chains[n]["L"] for n in names])
        for d in sheet["directives"]:
            t = d.split()
            if t[0][0] != "K":
                continue
            group = [names.index(x[2:]) for x in t[1:-1]]
            for i in group:
                for j in group:
                    if i != j:
                        m[i, j] = float(t[-1]) * math.sqrt(m[i, i] * m[j, j])
        return m + np.diag([chains[n]["Llk"] for n in names]), chains

    def test_resistance_and_inductance_matrix_match_the_analysis(self):
        for key in self.designs:
            for leakage in ("inductors", "coupling"):
                with self.subTest(design=key, leakage=leakage):
                    result, ref = self.export(key, leakage=leakage), self.reference(key)
                    L, chains = self.drawn_inductance(result["sheet"], ref["plan"])
                    want = np.array(ref["coupling"]["L_H"])
                    for i, w in enumerate(ref["plan"].windings):
                        self.close(chains[w.name]["R"], ref["dcr"]["windings"][w.name]["R_total"],
                                   what="R_dc " + w.name)
                        for j, v in enumerate(ref["plan"].windings):
                            self.close(L[i, j], want[i, j], places=5.5, what="L[%s,%s]" % (w.name, v.name))

    def test_separate_leakage_form_is_the_shared_path_plus_one_leg_each(self):
        for key in ("fwx", "three"):
            with self.subTest(design=key):
                result, ref = self.export(key), self.reference(key)
                model = result["model"]
                self.assertEqual(model["form"], "inductors")
                _, chains = self.drawn_inductance(result["sheet"], ref["plan"])
                for w in ref["plan"].windings:
                    self.close(chains[w.name]["L"], w.turns ** 2 * ref["A_L"], what="N^2 A_L " + w.name)
                    self.close(chains[w.name]["Llk"], ref["coupling"]["star"]["l_H"][w.name],
                               what="leakage leg " + w.name)
                    self.assertEqual(chains[w.name]["part"]["kind"], "ind2")
                    self.assertEqual(chains[w.name]["part"]["attr"].get("Type"), "ind")
                self.assertEqual(result["sheet"]["directives"],
                                 ["K1 " + " ".join("L_" + w.name for w in ref["plan"].windings) + " 1"])

    def test_four_windings_are_drawn_from_the_inductance_matrix(self):
        """Six pair leakages do not fit four star legs, so the model carries
        the leakage as a matrix and the drawing uses coupling factors."""
        result, ref = self.export("four"), self.reference("four")
        model = result["model"]
        self.assertEqual(ref["coupling"]["leakage_form"], "matrix")
        self.assertEqual((model["requested_form"], model["form"], model["leakage_form"]),
                         ("inductors", "coupling", "matrix"))
        self.assertEqual(model["negative_star"], [])
        parts = {p["name"]: p for p in result["sheet"]["parts"]}
        self.assertFalse([n for n in parts if n.startswith("Llk_")])
        names = [w.name for w in ref["plan"].windings]
        k = np.array(ref["coupling"]["k_matrix"])
        seen = {}
        for d in result["sheet"]["directives"]:
            t = d.split()
            seen[(names.index(t[1][2:]), names.index(t[2][2:]))] = float(t[3])
        self.assertEqual(sorted(seen), [(a, b) for a in range(4) for b in range(a + 1, 4)])
        for (i, j), value in seen.items():
            self.assertAlmostEqual(value, k[i, j], places=11)
            self.assertLess(value, 1.0)
        L = np.array(ref["coupling"]["L_H"])
        self.assertGreater(np.linalg.eigvalsh(L)[0], 0.0)
        written = " ".join(lines_of(os.path.join(result["folder"], "README.txt")))
        self.assertIn("4 windings have more pair leakages than one inductor per winding can hold",
                      " ".join(written.split()))
        self.assertTrue(any("4 windings have more pair leakages" in c
                            for c in result["sheet"]["comments"]))
        # every pair leakage of the analysis is in the drawn matrix: the energy of one
        # ampere in a against the balancing ampere-turns in b, the others open
        drawn, _ = self.drawn_inductance(result["sheet"], ref["plan"])
        turns = {w.name: w.turns for w in ref["plan"].windings}
        self.assertEqual(len(ref["coupling"]["leakage_pairs_H"]), 6)
        for (a, b), leak in ref["coupling"]["leakage_pairs_H"].items():
            i, j, r = names.index(a), names.index(b), turns[a] / turns[b]
            balanced = drawn[i, i] - 2 * r * drawn[i, j] + r * r * drawn[j, j]
            self.assertAlmostEqual(balanced / leak, 1.0, delta=2e-4, msg="%s-%s" % (a, b))

    def test_negative_leakage_leg_switches_to_coupling_factors(self):
        result, ref = self.export("sandwich"), self.reference("sandwich")
        star = ref["coupling"]["star"]["l_H"]
        self.assertLess(star["P1"], 0, "this stack is meant to have a negative leg")
        model = result["model"]
        self.assertEqual((model["requested_form"], model["form"], model["negative_star"]),
                         ("inductors", "coupling", ["P1"]))
        parts = {p["name"]: p for p in result["sheet"]["parts"]}
        self.assertFalse([n for n in parts if n.startswith("Llk_")])
        self.assertTrue(all(spice_number(p["attr"]["Value"]) > 0 for p in parts.values()
                            if p["kind"] != "cap"), "no negative resistor or inductor")
        k = np.array(ref["coupling"]["k_matrix"])
        names = [w.name for w in ref["plan"].windings]
        seen = {}
        for d in result["sheet"]["directives"]:
            t = d.split()
            seen[(names.index(t[1][2:]), names.index(t[2][2:]))] = float(t[3])
        self.assertEqual(sorted(seen), [(0, 1), (0, 2), (1, 2)])
        for (i, j), value in seen.items():
            self.assertAlmostEqual(value, k[i, j], places=11)
            self.assertLess(value, 1.0)
        self.assertIn("negative leg (P1)", "\n".join(lines_of(os.path.join(result["folder"], "README.txt"))))
        self.assertTrue(any("negative leg (P1)" in c for c in result["sheet"]["comments"]))

    def test_lumped_form_draws_the_reported_self_and_pair_values(self):
        for key, strays in ((k, flag) for k in self.designs for flag in (True, False)):
            with self.subTest(design=key, strays=strays):
                result = self.export(key, capacitance="lumped", strays=strays)
                ref = self.reference(key, strays=strays)
                self.assertEqual(result["model"]["capacitance"], "lumped")
                parts = {p["name"]: p for p in result["sheet"]["parts"]}
                cap, plan = ref["cap"], ref["plan"]
                for w in plan.windings:
                    c = parts["C_" + w.name]
                    self.assertEqual(sorted(c["nets"]), [w.name + "_IN", w.name + "_OUT"])
                    self.close(spice_number(c["attr"]["Value"]) * 1e12, cap["self"][w.name]["C_self_pF"],
                               what="C_self " + w.name)
                barrier, drawn = 0.0, set()
                role = {w.name: w.role for w in plan.windings}
                for (a, b), pf in cap["C_pairs_pF"].items():
                    if pf <= 0:
                        continue
                    c = parts.get("C_%s_%s" % (a, b)) or parts["C_%s_%s" % (b, a)]
                    drawn.add(c["name"])
                    self.assertEqual(sorted(c["nets"]), sorted([a + "_IN", b + "_IN"]))
                    self.close(spice_number(c["attr"]["Value"]) * 1e12, pf, what="C_pair %s-%s" % (a, b))
                    if role[a] != role[b]:
                        barrier += spice_number(c["attr"]["Value"]) * 1e12
                self.assertEqual({n for n in parts if n.count("_") == 2 and n.startswith("C_")}, drawn)
                if any(r != "primary" for r in role.values()):
                    self.close(barrier, cap["C_iso_pF"], places=5.5, what="barrier capacitance")
                self.assertEqual(len([p for p in parts.values() if p["kind"] == "cap"]),
                                 len(plan.windings) + len(drawn))

    # ------------------------------------------------- the capacitor network
    def drawn_capacitance(self, sheet, plan):
        """Nodal matrix (pF) of the capacitors on the drawing. Every capacitor
        must sit between two winding terminals."""
        terminals = [w.name + end for w in plan.windings for end in ("_IN", "_OUT")]
        at = {t: k for k, t in enumerate(terminals)}
        C = np.zeros((len(terminals), len(terminals)))
        for p in sheet["parts"]:
            if p["kind"] == "cap":
                a, b = at[p["nets"][0]], at[p["nets"][1]]
                c = spice_number(p["attr"]["Value"]) * 1e12
                C[a, a] += c
                C[b, b] += c
                C[a, b] -= c
                C[b, a] -= c
        return terminals, C

    @staticmethod
    def between(C, tied, plus, minus):
        """Capacitance between two nodes of the network C, with each group in
        'tied' joined into one node and every other node left to float."""
        owner = list(range(len(C)))
        for group in tied:
            for k in group:
                owner[k] = group[0]
        keep = sorted(set(owner))
        fold = np.zeros((len(C), len(keep)))
        for k, o in enumerate(owner):
            fold[k, keep.index(o)] = 1.0
        M = fold.T @ C @ fold
        p, m = keep.index(owner[plus]), keep.index(owner[minus])
        free = [k for k in range(len(keep)) if k not in (p, m)]
        v = np.zeros(len(keep))
        v[p] = 1.0
        if free:
            v[free] = np.linalg.lstsq(M[np.ix_(free, free)], -M[free, p], rcond=None)[0]
        return float(v @ M @ v)

    def interface_energy(self, key, voltage, strays=True):
        """Field energy (pF V^2) and the charge on each winding (pF V) for
        the given terminal voltages, straight from the lists of plates. Two
        layers ramp linearly along the turn, their starts a fraction g of a
        turn apart; the mean of y * ((y - g) mod 1) over a turn is
        1/3 - g/2 + g^2/2. strays adds what v7.9.1 added to the model: the
        sheets with one sheet between them, handled the same way, and every
        sheet against the core. The core is one potential and holds no net
        charge, so it sits at the capacitance-weighted mean of the sheets;
        a sheet that rises u around its turn holds u^2/12 beyond its mean."""
        plan, stack, _ = self.designs[key]
        placements, _, _ = tk.assemble_stack3d(self.d, plan, stack)
        layer = {pl.layer + 1: pl for pl in placements}
        turns = {w.name: w.turns for w in plan.windings}
        per_turn = lambda pl: (voltage[pl.winding + "_OUT"] - voltage[pl.winding + "_IN"]) / turns[pl.winding]
        start = lambda pl: voltage[pl.winding + "_IN"] + (pl.turn - 1) * per_turn(pl)
        energy, charge = 0.0, {w.name: 0.0 for w in plan.windings}
        if key not in self.plates:                          # the two lists, once for each design
            self.plates[key] = (tk.interface_capacitances(self.d, plan, stack),
                                tk.stray_capacitances(self.d, plan, stack, self.core))
        faces = list(self.plates[key][0])
        beside = self.plates[key][1] if strays else None
        if beside:
            faces += beside["skip"]
            mean = {no: start(layer[no]) + per_turn(layer[no]) / 2 for no in beside["core_pF"]}
            level = (sum(c * mean[no] for no, c in beside["core_pF"].items())
                     / sum(beside["core_pF"].values()))
            for no, c in beside["core_pF"].items():
                energy += 0.5 * c * ((mean[no] - level) ** 2 + per_turn(layer[no]) ** 2 / 12)
                charge[layer[no].winding] += c * (mean[no] - level)
        for face in faces:
            a, b = layer[face["layers"][0]], layer[face["layers"][1]]
            g = ((b.rot_deg - a.rot_deg) / 360.0) % 1.0
            d0, ua, ub = start(a) - start(b), per_turn(a), per_turn(b)
            cross = 1.0 / 3.0 - g / 2.0 + g * g / 2.0
            energy += 0.5 * face["C_pF"] * (d0 * d0 + d0 * (ua - ub) + ua * ua / 3 + ub * ub / 3
                                            - 2 * ua * ub * cross)
            mean = d0 + (ua - ub) / 2
            charge[a.winding] += face["C_pF"] * mean
            charge[b.winding] -= face["C_pF"] * mean
        return energy, charge

    def test_capacitor_network_holds_the_field_energy_for_any_voltages(self):
        """The default network (plates, sheets one apart, floating core) and
        the adjacent-plate network of v7.8, each against the closed form."""
        rng = np.random.default_rng(5)
        for key, strays in ((k, flag) for k in self.designs for flag in (True, False)):
            with self.subTest(design=key, strays=strays):
                result = self.export(key) if strays else self.export(key, strays=False)
                self.assertEqual(result["model"]["capacitance"], "network")   # the default form
                self.assertEqual(bool(result["model"]["strays"]), strays)
                plan = self.designs[key][0]
                terminals, C = self.drawn_capacitance(result["sheet"], plan)
                size = abs(C).max()
                self.assertGreater(np.linalg.eigvalsh(C)[0], -1e-5 * size, "the network must not store negative energy")
                net = tk.winding_capacitance_network(self.d, plan, self.designs[key][1],
                                                     core=self.core if strays else None)
                self.assertEqual(net["terminals"], terminals)
                self.assertLess(abs(net["C_pF"].sum(axis=1)).max(), 1e-12 * size)
                self.assertLess(abs(net["C_pF"] - C).max(), 1e-5 * size)
                self.assertEqual(np.array(result["model"]["C_matrix_F"]).shape, C.shape)
                self.assertLess(abs(np.array(result["model"]["C_matrix_F"]) * 1e12 - C).max(), 1e-5 * size)
                for _ in range(6):
                    v = rng.normal(size=len(terminals))
                    energy, charge = self.interface_energy(key, dict(zip(terminals, v)), strays)
                    self.assertAlmostEqual(0.5 * v @ C @ v, energy, delta=2e-5 * size * (v @ v))
                    self.assertAlmostEqual(0.5 * v @ net["C_pF"] @ v, energy, delta=1e-12 * size * (v @ v))
                    q = C @ v                                   # charge pushed into each terminal
                    for k, w in enumerate(plan.windings):
                        self.assertAlmostEqual(q[2 * k] + q[2 * k + 1], charge[w.name],
                                               delta=2e-5 * size * abs(v).max())

    def test_capacitor_network_shows_the_reported_self_pair_and_barrier_values(self):
        """Measured as the Winding capacitance window defines them."""
        for key, strays in ((k, flag) for k in self.designs for flag in (True, False)):
            with self.subTest(design=key, strays=strays):
                result = self.export(key) if strays else self.export(key, strays=False)
                ref = self.reference(key, strays=strays)
                plan, cap = ref["plan"], ref["cap"]
                terminals, C = self.drawn_capacitance(result["sheet"], plan)
                names = [w.name for w in plan.windings]
                ends = lambda n: [2 * names.index(n), 2 * names.index(n) + 1]
                for n in names:                                 # the other windings tied and floating
                    others = [ends(o) for o in names if o != n]
                    self.close(self.between(C, others, *ends(n)), cap["self"][n]["C_self_pF"],
                               places=5, what="C_self " + n)
                drawn_pairs = set()
                for (a, b), pf in cap["C_pairs_pF"].items():    # each winding shorted on itself
                    self.close(-C[np.ix_(ends(a), ends(b))].sum(), pf, places=5, what="C_pair %s-%s" % (a, b))
                    drawn_pairs.add(frozenset((a, b)))
                for p in result["model"]["pairs"]:              # nothing between windings that do not face
                    self.assertIn(frozenset((p["a"], p["b"])), drawn_pairs)
                primary = [k for w in plan.windings if w.role == "primary" for k in ends(w.name)]
                secondary = [k for w in plan.windings if w.role != "primary" for k in ends(w.name)]
                if secondary:
                    self.close(self.between(C, [primary, secondary], primary[0], secondary[0]),
                               cap["C_iso_pF"], places=5, what="barrier")

    def test_network_capacitors_are_named_by_their_terminals(self):
        for key in ("fwx", "three", "four"):
            with self.subTest(design=key):
                result = self.export(key)
                parts = {p["name"]: p for p in result["sheet"]["parts"] if p["kind"] == "cap"}
                letter = {"IN": "i", "OUT": "o"}
                for name, p in parts.items():
                    (wa, ea), (wb, eb) = [n.rsplit("_", 1) for n in p["nets"]]
                    if wa == wb:
                        self.assertEqual((name, {ea, eb}), ("C_" + wa, {"IN", "OUT"}))
                    else:
                        self.assertIn(name, ("C_%s%s_%s%s" % (wa, letter[ea], wb, letter[eb]),
                                             "C_%s%s_%s%s" % (wb, letter[eb], wa, letter[ea])))
                        self.assertNotEqual(spice_number(p["attr"]["Value"]), 0.0)
                heads = [c for c in result["sheet"]["comments"] if "one row for each pair" in c]
                self.assertEqual(len(heads), 1)
        negative = [p["name"] for p in self.export("fwx")["sheet"]["parts"]
                    if p["kind"] == "cap" and p["attr"]["Value"].startswith("-")]
        self.assertEqual(sorted(negative), ["C_P1", "C_S1"])    # interleaved: the across values go negative

    def test_one_turn_facing_one_turn_is_the_six_capacitor_set(self):
        plan, stack, _ = self.designs["pair"]
        net = tk.winding_capacitance_network(self.d, plan, stack)
        (face,) = net["interfaces"]
        placements, _, _ = tk.assemble_stack3d(self.d, plan, stack)
        top, bottom = sorted(placements, key=lambda pl: pl.layer)
        g = ((bottom.rot_deg - top.rot_deg) / 360.0) % 1.0
        c, h = face["C_pF"], 1.0 / 3.0 - g / 2.0 + g * g / 2.0
        want = {("P1_IN", "P1_OUT"): -c / 6, ("S1_IN", "S1_OUT"): -c / 6,
                ("P1_IN", "S1_IN"): c * h, ("P1_OUT", "S1_OUT"): c * h,
                ("P1_IN", "S1_OUT"): c * (0.5 - h), ("P1_OUT", "S1_IN"): c * (0.5 - h)}
        self.assertEqual(set(net["branches_pF"]), set(want))
        for nodes, value in want.items():
            self.assertAlmostEqual(net["branches_pF"][nodes], value, delta=1e-12 * c, msg=str(nodes))
        self.assertAlmostEqual(sum(want.values()) + c / 3, c, delta=1e-12 * c)   # the four between add up to C
        # aligned slits would give the familiar C/3, C/3, C/6, C/6 with -C/6 across each winding
        self.assertAlmostEqual(1.0 / 3.0 - 0 / 2.0 + 0 / 2.0, 1.0 / 3.0)
        parts = {p["name"]: p for p in self.export("pair", strays=False)["sheet"]["parts"]
                 if p["kind"] == "cap"}
        drawn = {tuple(sorted(p["nets"])): spice_number(p["attr"]["Value"]) * 1e12 for p in parts.values()}
        self.assertEqual(len(drawn), 6)
        for nodes, value in want.items():
            self.close(drawn[tuple(sorted(nodes))], value, what=str(nodes))
        # the default adds the core to the same six: each sheet is a face layer here
        whole = {tuple(sorted(p["nets"])): spice_number(p["attr"]["Value"]) * 1e12
                 for p in self.export("pair")["sheet"]["parts"] if p["kind"] == "cap"}
        self.assertEqual(set(whole), set(drawn))
        to_core = tk.stray_capacitances(self.d, plan, stack, self.core)["core_pF"]
        through = to_core[1] * to_core[2] / (to_core[1] + to_core[2])   # the two in series
        self.close(sum(whole[tuple(sorted(n))] for n in want if n[0][:2] != n[1][:2]), c + through,
                   places=5, what="P1 to S1, each shorted")

    def test_charge_between_windings_depends_on_which_ends_are_quiet(self):
        """The point of the network: the charge a primary swing pushes into
        the secondary, for each choice of quiet ends. The lumped form puts
        the whole pair capacitance between the IN terminals and misses it."""
        plan = self.designs["fwx"][0]
        ratio = plan.windings[1].turns / plan.windings[0].turns
        terminals, network = self.drawn_capacitance(self.export("fwx")["sheet"], plan)
        _, lumped = self.drawn_capacitance(self.export("fwx", capacitance="lumped")["sheet"], plan)
        size, off, table = abs(network).max(), [], {}
        for quiet_p in ("IN", "OUT"):
            for quiet_s in ("IN", "OUT"):
                with self.subTest(primary_quiet=quiet_p, secondary_quiet=quiet_s):
                    v = {"P1_IN": 1.0 if quiet_p == "OUT" else 0.0, "P1_OUT": 0.0 if quiet_p == "OUT" else -1.0,
                         "S1_IN": ratio if quiet_s == "OUT" else 0.0, "S1_OUT": 0.0 if quiet_s == "OUT" else -ratio}
                    _, charge = self.interface_energy("fwx", v)
                    vec = np.array([v[t] for t in terminals])
                    into_secondary = lambda C: float((C @ vec)[2:].sum())
                    self.assertAlmostEqual(into_secondary(network), charge["S1"], delta=2e-5 * size)
                    off.append(abs(into_secondary(lumped) - charge["S1"]) / abs(charge["S1"]))
                    table[quiet_p, quiet_s] = (into_secondary(network), into_secondary(lumped))
        self.assertGreater(max(off), 0.5, "the lumped form was expected to miss at least one case widely")
        # the figures README.md quotes for this stack (pC per volt across the primary)
        quoted = {("OUT", "OUT"): (-163.83, -327.66), ("OUT", "IN"): (-382.27, -546.10),
                  ("IN", "OUT"): (382.27, 218.44), ("IN", "IN"): (163.83, 0.0)}
        for ends, (net_pc, lumped_pc) in quoted.items():
            self.assertAlmostEqual(table[ends][0], net_pc, delta=0.02, msg=str(ends))
            self.assertAlmostEqual(table[ends][1], lumped_pc, delta=0.02, msg=str(ends))
        # first resonance of the bench in kHz: secondary floating, then its OUT terminal grounded;
        # and the charge the grounded bench reads through Rgnd_S1, the first row of that table
        for form, floating, grounded, pushed in (("network", 2031.2, 1476.4, -163.83),
                                                 ("lumped", 2064.2, 953.4, -327.66)):
            bench = self.export("fwx", capacitance=form)["model"]["bench"]
            self.assertAlmostEqual(bench["f_res_Hz"] / 1e3, floating, delta=0.5, msg=form)
            self.assertAlmostEqual(bench["f_res_grounded_Hz"] / 1e3, grounded, delta=0.5, msg=form)
            self.assertEqual(list(bench["Q_grounded_C"]), ["S1"])
            self.assertAlmostEqual(bench["Q_grounded_C"]["S1"] * 1e12, pushed, delta=0.02, msg=form)

    @staticmethod
    def first_natural_frequency(L, C_pF, grounded):
        """Lowest natural frequency (Hz) of the drawn inductors and capacitors
        without their resistors, the listed terminals grounded. Nodal
        equations in the terminal voltages V: each winding is an inductive
        branch between its own two terminals, so (E inv(L) E' - w^2 C) V = 0
        with E the branch ends. A winding left floating can sit at any level:
        that is the root at zero, which is skipped."""
        n = len(L)
        ends = np.zeros((2 * n, n))
        for k in range(n):
            ends[2 * k, k], ends[2 * k + 1, k] = 1.0, -1.0
        stiffness = ends @ np.linalg.inv(L) @ ends.T
        free = [k for k in range(2 * n) if k not in grounded]
        roots = np.linalg.eigvals(np.linalg.solve(C_pF[np.ix_(free, free)] * 1e-12,
                                                  stiffness[np.ix_(free, free)]))
        assert abs(roots.imag).max() <= 1e-6 * abs(roots).max(), "complex natural frequency"
        roots = np.sort(roots.real)
        return math.sqrt(roots[roots > 1e-9 * roots[-1]][0]) / (2 * math.pi)

    def test_floating_windings_settle_where_they_hold_no_net_charge(self):
        """The capacitance the bench shows at the first winding with the
        others open. Each winding carries the voltage the inductance ratios
        give it. With its OUT terminal grounded a winding takes whatever
        charge that calls for; left floating it takes the level that leaves
        it with none. Both against the field energy of the interfaces."""
        for key in ("fwx", "three", "sandwich", "four", "pair"):
            with self.subTest(design=key):
                result, ref = self.export(key), self.reference(key)
                names = [w.name for w in ref["plan"].windings]
                L = np.array(ref["coupling"]["L_H"])
                terminals, C = self.drawn_capacitance(result["sheet"], ref["plan"])
                size = abs(C).max()

                def volts(level):
                    return {n + end: (L[k, 0] / L[0, 0] if end == "_IN" else 0.0) + level[k]
                            for k, n in enumerate(names) for end in ("_IN", "_OUT")}

                bench = result["model"]["bench"]
                rest = np.zeros(len(names))
                energy, charge = self.interface_energy(key, volts(rest))
                self.close(bench["C_grounded_F"] * 1e12, 2 * energy, places=5, what="OUT terminals grounded")
                # the charge the bench reads through Rgnd, against the sum over the layers
                for n, q in bench.get("Q_grounded_C", {}).items():
                    self.assertIn(n, names[1:])
                    self.assertAlmostEqual(q * 1e12, charge[n], delta=1e-5 * size, msg="charge into " + n)
                    self.assertGreater(abs(q), 0.01 * bench["C_grounded_F"])
                # levels from the drawing: no net charge on any winding but the first
                x = np.array([volts(rest)[t] for t in terminals])
                lift = np.zeros((len(terminals), len(names) - 1))
                for k in range(1, len(names)):
                    lift[2 * k, k - 1] = lift[2 * k + 1, k - 1] = 1.0
                level = np.linalg.lstsq(lift.T @ C @ lift, -lift.T @ C @ x, rcond=None)[0]
                energy, charge = self.interface_energy(key, volts(np.concatenate(([0.0], level))))
                for n in names[1:]:
                    self.assertAlmostEqual(charge[n], 0.0, delta=1e-4 * size, msg="net charge on " + n)
                self.close(bench["C_open_F"] * 1e12, 2 * energy, places=5, what="others floating")
                self.assertLessEqual(bench["C_open_F"], bench["C_grounded_F"] * (1 + 1e-9))
                self.assertLessEqual(bench["f_res_grounded_Hz"], bench["f_res_Hz"] * (1 + 1e-9))
        single = self.export("choke")["model"]["bench"]
        self.assertNotIn("f_res_grounded_Hz", single)
        self.assertNotIn("C_grounded_F", single)

    def test_first_resonance_is_a_natural_frequency_of_the_drawn_network(self):
        """v7.9.1: the resonance stated is the lowest natural frequency of the
        whole network, not 1 / (2 pi sqrt(L C)) of the first winding alone.
        The two agree for one winding and part where leakage separates the
        windings; the estimate is always the higher of the two."""
        gap = {}
        # one turn under four, not interleaved, on a wide gap: leakage keeps the windings apart
        apart = (tk.WindingPlan("transformer", [tk.Winding("P1", "primary", 1, 1),
                                                tk.Winding("S1", "secondary", 4, 1)]),
                 tk.Stackup(["P1"] + ["S1"] * 4, "2 oz", 0.32, er=3.4, tan_d=0.002))
        for key, strays in [(k, flag) for k in self.designs for flag in (True, False)] + [("apart", True)]:
            with self.subTest(design=key, strays=strays):
                if key == "apart":
                    folder = os.path.join(self.tmp.name, "apart", "apart")
                    result = tk.export_ltspice(folder, self.d, *apart, core=self.core, mat=self.mat,
                                               gap_mm=1.0)
                    result["sheet"] = read_schematic(os.path.join(folder, "apart.asc"))
                    plan = apart[0]
                else:
                    result = self.export(key) if strays else self.export(key, strays=False)
                    plan = self.designs[key][0]
                L, _ = self.drawn_inductance(result["sheet"], plan)
                _, C = self.drawn_capacitance(result["sheet"], plan)
                bench = result["model"]["bench"]
                outs = list(range(1, 2 * len(plan.windings), 2))
                cases = [("f_res_Hz", "C_open_F", [1])]
                if len(plan.windings) > 1:
                    cases.append(("f_res_grounded_Hz", "C_grounded_F", outs))
                for f_key, c_key, grounded in cases:
                    found = self.first_natural_frequency(L, C, grounded)
                    self.assertAlmostEqual(bench[f_key] / found, 1.0, delta=2e-5, msg=f_key)
                    estimate = 1.0 / (2 * math.pi * math.sqrt(L[0, 0] * bench[c_key]))
                    self.assertGreaterEqual(estimate, found * (1 - 2e-5), f_key)
                    gap[key, strays, f_key] = estimate / found - 1.0
                if len(plan.windings) == 1:
                    self.assertAlmostEqual(gap[key, strays, "f_res_Hz"], 0.0, delta=2e-5)
        # where the windings are far apart the single-winding estimate is visibly high
        self.assertGreater(gap["apart", True, "f_res_Hz"], 0.03)
        self.assertGreater(gap["apart", True, "f_res_grounded_Hz"], 0.03)

    def test_temperature_moves_the_resistors_only(self):
        cold, hot = self.export("fwx"), self.export("fwx", temp_C=100.0)
        ref = self.reference("fwx", 100.0)
        a = {p["name"]: p["attr"]["Value"] for p in cold["sheet"]["parts"]}
        b = {p["name"]: p["attr"]["Value"] for p in hot["sheet"]["parts"]}
        self.assertEqual({n for n in a if a[n] != b[n]}, {"R_P1", "R_S1"})
        for n in ("P1", "S1"):
            self.close(spice_number(b["R_" + n]), ref["dcr"]["windings"][n]["R_total"], what="R at 100 C")
            self.assertGreater(spice_number(b["R_" + n]), 1.25 * spice_number(a["R_" + n]))

    # ------------------------------------------------ LTspice's own defaults
    def test_no_inductor_is_left_with_a_hidden_series_resistance(self):
        """LTspice adds 1 mohm to an inductor outside every K statement unless
        Rser is given; a dotted inductor must be named in a K statement."""
        for key in self.designs:
            for leakage in ("inductors", "coupling"):
                with self.subTest(design=key, leakage=leakage):
                    sheet = self.export(key, leakage=leakage)["sheet"]
                    coupled = {x for d in sheet["directives"] if d[0] == "K" for x in d.split()[1:-1]}
                    for p in sheet["parts"]:
                        if p["kind"] == "ind":
                            self.assertNotIn(p["name"], coupled)
                            self.assertEqual(p["attr"].get("SpiceLine"), "Rser=0", p["name"])
                        if p["kind"] == "ind2":
                            self.assertIn(p["name"], coupled)

    def test_single_winding_is_one_plain_inductor(self):
        result = self.export("choke")
        sheet = result["sheet"]
        self.assertEqual(sorted((p["name"], p["kind"]) for p in sheet["parts"]),
                         [("C_P1", "cap"), ("L_P1", "ind"), ("R_P1", "res")])
        self.assertEqual(sheet["directives"], [])
        self.assertEqual(result["model"]["couplings"], [])
        symbol = read_symbol(os.path.join(result["folder"], result["name"] + ".asy"))
        self.assertEqual([(p["name"], p["xy"]) for p in symbol["pins"]],
                         [("P1_IN", (0, -64)), ("P1_OUT", (0, 64))])

    # ------------------------------------------------- netlist, symbol, bench
    def test_charge_is_not_promised_where_the_bench_cannot_show_it(self):
        """5 T against 4 T, interleaved: the secondary swings almost with the
        primary, so the charge between them is a small remainder of two large
        terms and follows every small error of the induced voltage. The
        model value is still the layer sum; the bench is not asked to show it."""
        plan = tk.WindingPlan("transformer", [tk.Winding("P1", "primary", 5, 1),
                                              tk.Winding("S1", "secondary", 4, 1)])
        stack = tk.Stackup(["P1", "S1"] * 4 + ["P1"], "2 oz", 0.127, er=3.4, tan_d=0.002)
        folder = os.path.join(self.tmp.name, "remainder", "remainder")
        result = tk.export_ltspice(folder, self.d, plan, stack, core=self.core, mat=self.mat, gap_mm=0.0)
        bench = result["model"]["bench"]
        self.assertNotIn("Q_grounded_C", bench)
        self.assertNotIn("Q_band_Hz", bench)
        written = " ".join(read_schematic(os.path.join(folder, "remainder_tb.asc"))["comments"]
                           + lines_of(os.path.join(folder, "README.txt")))
        self.assertNotIn("I(Rgnd_", written)
        self.assertNotIn("charge into", written)
        # why: the same sum, with the secondary voltage one percent short, moves by far more than that
        C = np.array(result["model"]["C_matrix_F"])
        L = np.array(result["model"]["L_H"])
        into_s1 = lambda v_s: float((C @ np.array([1.0, 0.0, v_s, 0.0]))[2:].sum())
        ratio = L[1, 0] / L[0, 0]
        self.assertGreater(abs(into_s1(ratio)), 0.01 * bench["C_grounded_F"])        # a real share
        self.assertGreater(abs(into_s1(0.99 * ratio) / into_s1(ratio) - 1.0), 0.02)

    def test_one_turn_meets_only_the_core(self):
        """One turn faces no copper at another potential. What is left is its
        own rise of one turn against the floating core: a twelfth of the
        capacitance from the copper to the core, on one layer or on two
        sheets in parallel."""
        for sheets, form in ((1, "network"), (2, "network"), (2, "lumped")):
            with self.subTest(sheets=sheets, form=form):
                plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 1, sheets)])
                stack = tk.Stackup(["P1"] * sheets, "2 oz", 0.127, er=3.4, tan_d=0.002)
                folder = os.path.join(self.tmp.name, "core_%d_%s" % (sheets, form), "bare")
                result = tk.export_ltspice(folder, self.d, plan, stack, core=self.core, mat=self.mat,
                                           gap_mm=0.1, capacitance=form)
                sheet = read_schematic(os.path.join(folder, "bare.asc"))
                parts = {p["name"]: p for p in sheet["parts"]}
                self.assertEqual(sorted(parts), ["C_P1", "L_P1", "R_P1"])
                to_core = tk.stray_capacitances(self.d, plan, stack, self.core)
                self.assertEqual(to_core["skip"], [])
                self.close(spice_number(parts["C_P1"]["attr"]["Value"]) * 1e12,
                           to_core["core_total_pF"] / 12.0, what="C_P1")
                bench = result["model"]["bench"]
                self.close(bench["f_res_Hz"], 1.0 / (2 * math.pi * math.sqrt(
                    bench["L_open_H"] * to_core["core_total_pF"] / 12.0 * 1e-12)), places=5,
                    what="resonance")

    def test_one_turn_has_no_capacitor_and_no_resonance_is_promised(self):
        """With the adjacent plates alone there is nothing to draw and nothing
        to promise, on one layer or on two sheets in parallel."""
        for sheets, form in ((1, "network"), (2, "network"), (2, "lumped")):
            with self.subTest(sheets=sheets, form=form):
                plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 1, sheets)])
                stack = tk.Stackup(["P1"] * sheets, "2 oz", 0.127, er=3.4, tan_d=0.002)
                folder = os.path.join(self.tmp.name, "bare_%d_%s" % (sheets, form), "bare")
                result = tk.export_ltspice(folder, self.d, plan, stack, core=self.core, mat=self.mat,
                                           gap_mm=0.1, capacitance=form, strays=False)
                sheet = read_schematic(os.path.join(folder, "bare.asc"))
                self.assertEqual(sorted(p["name"] for p in sheet["parts"]), ["L_P1", "R_P1"])
                self.assertNotIn("f_res_Hz", result["model"]["bench"])
                bench = read_schematic(os.path.join(folder, "bare_tb.asc"))
                written = " ".join(sheet["comments"] + bench["comments"]
                                   + lines_of(os.path.join(folder, "README.txt")))
                self.assertNotIn("C_", written)
                self.assertNotIn("about", written)
                self.assertNotIn("self capacitance", written)
                self.assertIn("no resonance", " ".join(bench["comments"]))
                self.assertEqual([ln for ln in lines_of(os.path.join(folder, "bare.cir")) if ln[:1] == "C"], [])

    def test_resonance_beyond_the_sweep_is_marked_as_such(self):
        plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 2, 1)])
        stack = tk.Stackup(["P1", "P1"], "2 oz", 0.127, er=3.4, tan_d=0.002)
        seen = {}
        for gap in (0.3, 3.0):
            folder = os.path.join(self.tmp.name, "far_%g" % gap, "far")
            result = tk.export_ltspice(folder, self.d, plan, stack, core=self.core, mat=self.mat, gap_mm=gap)
            bench = read_schematic(os.path.join(folder, "far_tb.asc"))
            stop = spice_number(next(d for d in bench["directives"] if d.startswith(".ac ")).split()[-1])
            readme = " ".join(lines_of(os.path.join(folder, "README.txt")))
            seen[gap] = (result["model"]["bench"]["f_res_Hz"] > stop,
                         "beyond this sweep" in " ".join(bench["comments"]),
                         "beyond the bench sweep" in readme)
        self.assertEqual(seen, {0.3: (False, False, False), 3.0: (True, True, True)})

    def test_netlist_is_the_drawn_circuit(self):
        for key in self.designs:
            for leakage, capacitance in (("inductors", "network"), ("coupling", "network"),
                                         ("inductors", "lumped")):
                with self.subTest(design=key, leakage=leakage, capacitance=capacitance):
                    result = self.export(key, leakage=leakage, capacitance=capacitance)
                    rows = [r for r in lines_of(os.path.join(result["folder"], result["name"] + ".cir")) if r]
                    ports = [w["name"] + e for w in result["model"]["windings"] for e in ("_IN", "_OUT")]
                    self.assertEqual(rows[2], ".subckt %s %s" % (result["name"], " ".join(ports)))
                    self.assertEqual(rows[-1], ".ends " + result["name"])
                    cards = {r.split()[0]: r.split() for r in rows[3:-1] if r[0] in "RLC"}
                    parts = {p["name"]: p for p in result["sheet"]["parts"]}
                    self.assertEqual(set(cards), set(parts))
                    same = {}                               # netlist node -> drawn net
                    for name, card in cards.items():
                        p = parts[name]
                        self.assertEqual(spice_number(card[3]), spice_number(p["attr"]["Value"]), name)
                        self.assertEqual("Rser=0" in card, p["attr"].get("SpiceLine") == "Rser=0", name)
                        ways = [list(zip(card[1:3], p["nets"]))]
                        if p["kind"] != "ind2":             # only a dotted inductor has a polarity
                            ways.append(list(zip(card[1:3], p["nets"][::-1])))
                        fits = [w for w in ways if all(
                            (a == b if a in ports else b not in ports) and same.get(a, b) == b
                            for a, b in w)]
                        self.assertEqual(len(fits), 1, "%s is wired differently from the netlist" % name)
                        same.update(fits[0])
                    self.assertEqual(len(set(same.values())), len(same))
                    self.assertEqual(sorted(r for r in rows[3:-1] if r[0] == "K"),
                                     sorted(d for d in result["sheet"]["directives"] if d[0] == "K"))

    def test_symbol_pins_are_the_terminals_in_netlist_order(self):
        for key in self.designs:
            with self.subTest(design=key):
                result = self.export(key)
                symbol = read_symbol(os.path.join(result["folder"], result["name"] + ".asy"))
                ports = [w["name"] + e for w in result["model"]["windings"] for e in ("_IN", "_OUT")]
                self.assertEqual(symbol["type"], "BLOCK")
                self.assertEqual([p["name"] for p in sorted(symbol["pins"], key=lambda p: p["order"])], ports)
                self.assertEqual([p["order"] for p in symbol["pins"]], list(range(1, len(ports) + 1)))
                self.assertEqual({p["name"] for p in symbol["pins"]},
                                 {f[2] for f in result["sheet"]["flags"]} - {"0"})
                self.assertEqual(len(result["sheet"]["ports"]), len(ports))
                xy = [p["xy"] for p in symbol["pins"]]
                self.assertEqual(len(set(xy)), len(xy))
                self.assertTrue(all(v % 16 == 0 for p in xy for v in p), "pins must sit on the grid")
                self.assertIn(result["name"], symbol["texts"])
                self.assertEqual(symbol["window"][0], "0")       # the instance name is shown
                for w in result["model"]["windings"]:            # IN above OUT, one column
                    a = next(p["xy"] for p in symbol["pins"] if p["name"] == w["name"] + "_IN")
                    b = next(p["xy"] for p in symbol["pins"] if p["name"] == w["name"] + "_OUT")
                    self.assertEqual(a[0], b[0])
                    self.assertLess(a[1], b[1])

    def test_bench_drives_the_first_winding_and_lets_the_rest_float(self):
        for key in self.designs:
            with self.subTest(design=key):
                result = self.export(key)
                name = result["name"]
                bench = read_schematic(os.path.join(result["folder"], name + "_tb.asc"))
                parts = {p["name"]: p for p in bench["parts"]}
                block = parts["X1"]
                self.assertEqual(block["kind"], name)
                nets = dict(zip([n for n, _ in block["pins"]], block["nets"]))
                windings = [w["name"] for w in result["model"]["windings"]]
                first, others = windings[0], windings[1:]
                self.assertEqual(parts["V1"]["nets"], [first + "_IN", "0"])
                self.assertEqual(parts["V1"]["attr"]["Value"], "AC 1")
                self.assertEqual(nets[first + "_IN"], first + "_IN")
                self.assertEqual(nets[first + "_OUT"], "0")
                self.assertEqual(len(set(nets.values())), len(nets), "two terminals share a net")
                for w in others:
                    # off ground at both ends: a load across the winding, and one resistor
                    # from its OUT terminal to ground
                    self.assertNotIn("0", (nets[w + "_IN"], nets[w + "_OUT"]))
                    load, tie = parts["Rload_" + w], parts["Rgnd_" + w]
                    self.assertEqual(sorted(load["nets"]), sorted([nets[w + "_IN"], nets[w + "_OUT"]]))
                    self.assertEqual(load["attr"]["Value"], "{RLOAD}")
                    self.assertEqual(sorted(tie["nets"]), sorted([nets[w + "_OUT"], "0"]))
                    self.assertEqual(tie["attr"]["Value"], "{RGND}")
                self.assertEqual(len(parts), 2 + 2 * len(others))
                self.assertEqual(sorted(bench["directives"]), sorted(
                    [".ac dec 100 1 100Meg"]
                    + ([".step param RLOAD list 1G 1u", ".param RGND=1G"] if others else [])))

    def test_bench_notes_promise_what_the_drawn_network_does(self):
        """The readings written on the bench, against a direct solve of the
        drawn R and L network seen from the first winding."""
        prefix = {"": 1.0, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}
        for key in ("fwx", "three", "sandwich", "four", "choke"):
            with self.subTest(design=key):
                result, ref = self.export(key), self.reference(key)
                L, chains = self.drawn_inductance(result["sheet"], ref["plan"])
                names = [w.name for w in ref["plan"].windings]
                R = np.diag([chains[n]["R"] for n in names])
                bench = read_schematic(os.path.join(result["folder"], result["name"] + "_tb.asc"))
                notes = " ".join(bench["comments"])
                stated = [float(v) * prefix[p] for v, p in
                          re.findall(r"([0-9.]+) ([munp]?)(?:ohm|H)\b", notes)]
                expect = result["model"]["bench"]
                self.assertEqual(expect["driven"], names[0])
                self.close(expect["R_open_ohm"], R[0, 0], what="R, others open")
                self.close(expect["L_open_H"], L[0, 0], what="L, others open")
                # first resonance, others open: the windings are series R-L branches between
                # their own terminals. The bench grounds OUT of the first; every other winding
                # has 1G across it and RGND from its OUT terminal to ground (1G, then 1u).
                terminals, C = self.drawn_capacitance(result["sheet"], ref["plan"])
                ends = np.zeros((len(terminals), len(names)))
                for k in range(len(names)):
                    ends[2 * k, k], ends[2 * k + 1, k] = 1.0, -1.0

                live = [0] + list(range(2, len(terminals)))

                def driven_open(f, r_gnd):
                    """Voltages of the live terminals for 1 A into the first IN terminal."""
                    y = (ends @ np.linalg.inv(R + 2j * math.pi * f * L) @ ends.T
                         + 2j * math.pi * f * C * 1e-12 + ends[:, 1:] @ ends[:, 1:].T / 1e9)
                    for k in range(1, len(names)):
                        y[2 * k + 1, 2 * k + 1] += 1.0 / r_gnd
                    return np.linalg.solve(y[np.ix_(live, live)], np.eye(len(live))[0])

                seen_open = lambda f, r_gnd: driven_open(f, r_gnd)[0]

                promised = [float(v) * {"GHz": 1e9, "MHz": 1e6, "kHz": 1e3, "Hz": 1.0}[unit]
                            for v, unit in re.findall(r"about ([0-9.]+) (GHz|MHz|kHz|Hz)", notes)]
                cases = [("f_res_Hz", 1e9)] + ([("f_res_grounded_Hz", 1e-6)] if len(names) > 1 else [])
                self.assertEqual(len(promised), len(cases))
                for stated_f, (which, r_gnd) in zip(promised, cases):
                    self.assertAlmostEqual(stated_f / expect[which], 1.0, delta=1e-3, msg=which)
                    scan = stated_f * np.logspace(-0.2, 0.2, 801)
                    peak = scan[int(np.argmax([abs(seen_open(f, r_gnd)) for f in scan]))]
                    self.assertAlmostEqual(peak / stated_f, 1.0, delta=0.01, msg=which)
                if len(names) > 1:
                    self.assertIn("RGND = 1G", notes)
                    self.assertIn(".param RGND=1u", notes)
                # charge pushed into another winding: the current through its Rgnd over 2 pi f,
                # per volt at the source, with RGND a short (1 mohm here) and the others open
                written = [float(v) * prefix.get(p_, 1e-15) for v, p_ in re.findall(r"([0-9.]+) ([munpf]?)C\b", notes)]
                pushed = expect.get("Q_grounded_C", {})
                self.assertEqual(len(written), len(pushed))
                for stated_q, (n, q) in zip(written, pushed.items()):
                    self.close(stated_q, abs(q), what="charge into " + n)
                    self.assertIn("I(Rgnd_%s)/(2*pi*freq)" % (n if len(pushed) == 1 else "<winding>"), notes)
                    out = live.index(2 * names.index(n) + 1)
                    lo, hi = expect["Q_band_Hz"]
                    self.assertIn("between %s and %s" % (tk._ltspice_frequency(lo), tk._ltspice_frequency(hi)), notes)
                    for f, tolerance in ((lo, 0.012), (math.sqrt(lo * hi), 0.003), (hi, 0.012)):
                        v = driven_open(f, 1e-3)
                        reading = abs(v[out] / v[0] / 1e-3) / (2 * math.pi * f)
                        self.assertAlmostEqual(reading / abs(q), 1.0, delta=tolerance,
                                               msg="charge into %s at %.4g Hz" % (n, f))
                if len(names) == 1:
                    self.assertEqual(len(stated), 2)
                    self.assertNotIn("R_short_ohm", expect)
                    continue
                # three or more windings: two inductance levels when they differ visibly
                two = expect.get("L_short_low_H", 0.0) > 1.01 * expect["L_short_H"]
                self.assertEqual("L_short_low_H" in expect, len(names) > 2)
                order = ["R_open_ohm", "L_open_H", "R_short_ohm"] + ["L_short_low_H"] * two + ["L_short_H"]
                self.assertEqual(len(stated), len(order))
                for got, name in zip(stated, order):
                    self.close(got, expect[name], what="note for " + name)

                def seen(f):                               # other windings shorted
                    z = R + 2j * math.pi * f * L
                    return z[0, 0] - z[0, 1:] @ np.linalg.solve(z[1:, 1:], z[1:, 0])

                f_low = (expect["R_short_ohm"] - expect["R_open_ohm"]) / (2 * math.pi * L[0, 0])
                f_high = expect["R_short_ohm"] / (2 * math.pi * expect["L_short_H"])
                self.assertGreater(f_high, 100 * f_low, "no plateau to read")
                plateau = seen(math.sqrt(f_low * f_high))
                self.assertAlmostEqual(plateau.real / expect["R_short_ohm"], 1.0, delta=0.01)
                far = 1e4 * f_high
                self.assertAlmostEqual(seen(far).imag / (2 * math.pi * far) / expect["L_short_H"], 1.0,
                                       delta=1e-4)
                self.assertLess(abs(seen(f_low / 1e3) - R[0, 0]) / R[0, 0], 0.01)   # falls back to R of the winding
                if len(names) < 3:
                    continue
                # Several shorted windings. An ideal core leaves only ampere-turn balance: at
                # its low end the shorted windings share the current by resistance.
                turns = np.array([w.turns for w in ref["plan"].windings], dtype=float)
                exact = (np.diag([ref["dcr"]["windings"][n]["R_total"] for n in names]),
                         np.array(ref["coupling"]["L_H"]))

                def seen_with_ideal_core(f):
                    z = exact[0] + 2j * math.pi * f * exact[1]
                    k = len(names) - 1
                    system = np.zeros((k + 1, k + 1), dtype=complex)
                    system[:k, :k], system[:k, k], system[k, :k] = z[1:, 1:], turns[1:], turns[1:]
                    solved = np.linalg.solve(system, np.concatenate((-z[1:, 0], [-turns[0]])))
                    return z[0, 0] + z[0, 1:] @ solved[:k] + turns[0] * solved[k]

                low = 1e-3 * f_high
                self.assertAlmostEqual(seen_with_ideal_core(low).imag / (2 * math.pi * low)
                                       / expect["L_short_low_H"], 1.0, delta=1e-4)
                self.assertGreaterEqual(expect["L_short_low_H"], expect["L_short_H"] * (1 - 1e-3))
                # on the drawing, the inductance above the plateau stays between the two levels
                for f in f_high * np.logspace(0, 4, 41):
                    reading = seen(f).imag / (2 * math.pi * f)
                    self.assertLessEqual(reading, expect["L_short_low_H"] * 1.01)
                    self.assertGreaterEqual(reading, expect["L_short_H"] * (1 - 1e-4))

    # ---------------------------------------------------------------- helpers
    def test_numbers_use_spice_suffixes_ltspice_reads(self):
        exact = {0: "0", 1: "1", 12.595e-3: "12.595m", 177.866e-6: "177.866u", 2.70877e-9: "2.70877n",
                 544.575e-12: "544.575p", 3.3e-15: "3.3f", 4700.0: "4.7k", 2.2e6: "2.2Meg", 1e9: "1G",
                 -0.5: "-500m"}
        for value, text in exact.items():
            with self.subTest(value=value):
                self.assertEqual(tk.ltspice_number(value), text)
        for exponent in range(-22, 15):                     # past both ends of the suffix table
            for mantissa in (1.0, 2.5, 9.999994, 9.999996):
                value = mantissa * 10.0 ** exponent
                text = tk.ltspice_number(value)
                with self.subTest(value=value, text=text):
                    self.assertTrue(text.isascii())
                    self.assertNotRegex(text, r"M(?!eg)")   # a bare M would read as milli
                    self.assertAlmostEqual(spice_number(text) / value, 1.0, places=5)
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                tk.ltspice_number(bad)

    def test_names_are_made_safe_for_files_and_subcircuits(self):
        self.assertEqual(tk.ltspice_name("PM-FWX-01"), "PM_FWX_01")
        self.assertEqual(tk.ltspice_name("  ER23/3.6/13 5T:2T  "), "ER23_3_6_13_5T_2T")
        self.assertEqual(tk.ltspice_name("µ-choke é"), "choke")
        self.assertEqual(tk.ltspice_name("___"), "planar_magnetic")
        plan, stack, gap = self.designs["fwx"]
        folder = os.path.join(self.tmp.name, "named", "PM-FWX-01 rev B")
        result = tk.export_ltspice(folder, self.d, plan, stack, core=self.core, mat=self.mat, gap_mm=gap)
        self.assertEqual(result["name"], "PM_FWX_01_rev_B")
        self.assertIn("PM_FWX_01_rev_B_tb.asc", os.listdir(folder))

    def test_refusals_leave_nothing_behind(self):
        plan, stack, gap = self.designs["fwx"]
        base = os.path.join(self.tmp.name, "refused")
        os.makedirs(base)
        taken = os.path.join(base, "taken")
        open(taken, "w").close()
        args = dict(core=self.core, mat=self.mat, gap_mm=gap)
        with self.assertRaisesRegex(ValueError, "not a folder"):
            tk.export_ltspice(taken, self.d, plan, stack, **args)
        with self.assertRaisesRegex(ValueError, "leakage"):
            tk.export_ltspice(os.path.join(base, "a"), self.d, plan, stack, leakage="tee", **args)
        with self.assertRaisesRegex(ValueError, "capacitance"):
            tk.export_ltspice(os.path.join(base, "a"), self.d, plan, stack, capacitance="pi", **args)
        for stock in ("ind", "Cap", "RES", "ind2", "voltage"):   # would shadow LTspice's own symbol
            with self.assertRaisesRegex(ValueError, "stock LTspice symbol"):
                tk.export_ltspice(os.path.join(base, stock), self.d, plan, stack, **args)
        with self.assertRaisesRegex(ValueError, "material"):
            tk.export_ltspice(os.path.join(base, "b"), self.d, plan, stack, core=self.core)
        with self.assertRaises(ValueError):
            tk.export_ltspice(os.path.join(base, "c"), self.d, plan, stack, temp_C=float("nan"), **args)
        wrong = tk.Stackup(["P1"] * 5 + ["S1"] * 5)               # ten layers for a 5 T + 2 T x 3 plan
        with self.assertRaises(ValueError):
            tk.export_ltspice(os.path.join(base, "d"), self.d, plan, wrong, **args)
        self.assertEqual(os.listdir(base), ["taken"])


if __name__ == "__main__":
    unittest.main()

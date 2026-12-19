"""Q3D layer-matrix checks (v7.9). Run with python -m unittest discover.

Three things are held here. The one-net-per-layer build script is replayed
against a recording stand-in for the AEDT scripting objects, and the bodies
it unites are read back from the recorded calls. The matrix reader is fed
files laid out as Q3D writes them and as people paste them. The reduction to
the winding terminals is compared with the stored field energy, worked out
here by sampling the voltage around every turn and, for a floating core, by
solving for the core potentials directly. Q3D itself is not run.
"""
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

import planar_magnetics_toolkit as tk


class _Recorder:
    """Stands in for oDesktop and everything reached from it."""

    def __init__(self, log):
        self._log = log

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)

        def call(*args, **_kwargs):
            self._log.append((name, args))
            return _Recorder(self._log)
        return call


def replay(path):
    """Run a generated AEDT script; return the calls it made as (method, args)."""
    log = []
    stub = types.ModuleType("ScriptEnv")
    stub.Initialize = lambda *a, **k: None
    before = sys.modules.get("ScriptEnv")
    sys.modules["ScriptEnv"] = stub
    try:
        with open(path, encoding="utf-8") as fh:
            exec(compile(fh.read(), str(path), "exec"),
                 {"oDesktop": _Recorder(log), "__name__": "__aedt__"})
    finally:
        if before is None:
            del sys.modules["ScriptEnv"]
        else:
            sys.modules["ScriptEnv"] = before
    return log


def keyed(items):
    """An AEDT argument list ["NAME:x", "Key:=", value, ...] as a dict."""
    out, key = {}, None
    for item in items:
        if isinstance(item, str) and item.endswith(":="):
            key = item[:-2]
        elif key is not None:
            out[key] = item
            key = None
    return out


def mm(text):
    return float(str(text).replace("mm", ""))


def flat_text(obj):
    if isinstance(obj, (list, tuple)):
        return " ".join(flat_text(x) for x in obj)
    return str(obj)


class _Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = Path(tk.__file__).resolve().parent
        entry = tk.load_core_library(app / "planar_magnetics_cores.json")["ER23/3.6/13"]
        models = tk.load_material_library(app / "planar_magnetics_materials.json")
        cls.core = tk.core_from_json(entry)
        cls.mat = tk.mat_adapter(entry, models["3F36_simple"])
        cls.d = tk.derive(cls.core, tk.Margins())
        film = dict(cu_weight="2 oz", dielectric_mm=0.127, er=3.4, tan_d=0.002)
        W = tk.Winding
        # 5 T against 2 T x 3 sheets on eleven interleaved layers, and three smaller stacks
        cls.platform = (
            tk.WindingPlan("transformer", [W("P1", "primary", 5), W("S1", "secondary", 2, 3)]),
            tk.Stackup(["S1", "P1"] * 5 + ["S1"],
                       layer_turns=[1, 1, 2, 2, 1, 3, 2, 4, 1, 5, 2], **film))
        cls.forward = (
            tk.WindingPlan("transformer", [W("P1", "primary", 5), W("S1", "secondary", 2, 2)]),
            tk.Stackup(["P1", "S1"] * 4 + ["P1", "-"],
                       layer_turns=[1, 1, 2, 1, 3, 2, 4, 2, 5, None], **film))
        cls.three = (
            tk.WindingPlan("transformer", [W("P1", "primary", 3), W("S1", "secondary", 3),
                                           W("S2", "secondary", 3)]),
            tk.Stackup(["S1", "P1", "S2", "S2", "P1", "S1", "S1", "P1", "S2"], **film))
        cls.choke = (
            tk.WindingPlan("inductor", [W("P1", "primary", 3, 2)]),
            tk.Stackup(["P1"] * 6, layer_turns=[1, 1, 2, 2, 3, 3], **film))
        cls.spaced = (                                   # two blank layers in the barrier
            tk.WindingPlan("transformer", [W("P1", "primary", 2), W("S1", "secondary", 2)]),
            tk.Stackup(["P1", "P1", "-", "-", "S1", "S1"], **film))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def layers(self, plan, stack):
        placements, vias, _ = tk.assemble_stack3d(self.d, plan, stack)
        return sorted(placements, key=lambda pl: pl.layer), vias

    def export(self, plan, stack, name="build.py", **options):
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        tk.export_q3d_script(str(path), self.d, plan, stack, core=self.core, mat=self.mat,
                             material_grade="3F36_simple", **options)
        return path


# ------------------------------------------------------------------------------
# the build script
# ------------------------------------------------------------------------------
class LayerScriptTests(_Design):
    def test_default_export_does_not_change(self):
        plan, stack = self.forward
        plain = self.export(plan, stack, "one/part.py").read_text(encoding="utf-8")
        named = self.export(plan, stack, "two/part.py",
                            layers_as_nets=False).read_text(encoding="utf-8")
        self.assertEqual(plain, named)
        self.assertIn("AssignSource", plain)
        self.assertNotIn("PM_CORE_CONDUCTOR", plain)
        self.assertEqual(sorted(os.listdir(self.base / "one")),
                         ["part.py", "part_expected_matrices.txt"])

    def test_every_copper_layer_is_one_body_named_like_its_turn(self):
        for plan, stack in (self.platform, self.forward, self.three, self.choke):
            order, _ = self.layers(plan, stack)
            names = [tk.layer_net_name(pl) for pl in order]
            self.assertEqual(names, ["%s_t%d_L%02d" % (pl.winding, pl.turn, pl.layer + 1)
                                     for pl in order])
            calls = replay(self.export(plan, stack, layers_as_nets=True))
            outlines = [keyed(args[1])["Name"] for method, args in calls
                        if method == "CreatePolyline" and keyed(args[1])["Name"] in names]
            self.assertEqual(sorted(outlines), sorted(names))
            unions = [keyed(args[0])["Selections"].split(",") for method, args in calls
                      if method == "Unite"]
            for parts in unions:
                # no union may hold copper of two layers
                self.assertLessEqual(len(set(parts) & set(names)), 1, parts)
            for name in names:
                mine = [parts for parts in unions if name in parts]
                self.assertTrue(mine, name)
                for parts in mine:
                    self.assertEqual(parts[0], name)        # the body keeps the turn's name
            # the winding names of the default build are not bodies here
            for winding in plan.windings:
                self.assertFalse(any(winding.name in parts for parts in unions))

    def test_barrels_are_cut_between_the_layers_they_join(self):
        for plan, stack in (self.platform, self.forward, self.three, self.choke, self.spaced):
            order, vias = self.layers(plan, stack)
            t_cu = tk.CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
            top = (len(stack.layer_windings) - 1) * (t_cu + stack.dielectric_mm) + t_cu
            turns = {w.name: w.turns for w in plan.windings}
            spans = tk.via_barrel_spans(order, vias, plan, stack)
            self.assertEqual(len(spans), len(vias))
            links = {w.name: [] for w in plan.windings}
            for via, pieces in zip(vias, spans):
                joined = [pl for pl, _, _ in pieces]
                self.assertEqual(joined, sorted(joined, key=lambda pl: pl.layer))   # top down
                self.assertTrue(all(pl.winding == via.winding for pl in joined))
                on = sorted({pl.turn for pl in joined})
                if via.kind == "in":
                    self.assertEqual(on, [1])
                elif via.kind == "out":
                    self.assertEqual(on, [turns[via.winding]])
                else:
                    self.assertEqual(on, [on[0], on[0] + 1])
                    links[via.winding].append(on[0])
                # every sheet of the turns it joins, and no other
                self.assertEqual(joined, [pl for pl in order
                                          if pl.winding == via.winding and pl.turn in on])
                self.assertAlmostEqual(pieces[0][2], top, places=9)
                self.assertAlmostEqual(pieces[-1][1], 0.0, places=9)
                for pl, low, high in pieces:
                    self.assertLessEqual(low, pl.z_mm + 1e-9)
                    self.assertGreaterEqual(high, pl.z_mm + t_cu - 1e-9)
                for (upper, cut_top, _), (lower, _, cut_bottom) in zip(pieces, pieces[1:]):
                    self.assertAlmostEqual(cut_top - cut_bottom, stack.dielectric_mm, places=9)
                    between = 0.5 * (upper.z_mm + lower.z_mm + t_cu)
                    self.assertAlmostEqual(0.5 * (cut_top + cut_bottom), between, places=9)
            for name, found in links.items():
                self.assertEqual(sorted(found), list(range(1, turns[name])))

    def test_barrel_pieces_and_pins_join_their_own_layer(self):
        for plan, stack in (self.platform, self.three, self.choke):
            order, vias = self.layers(plan, stack)
            names = [tk.layer_net_name(pl) for pl in order]
            spans = tk.via_barrel_spans(order, vias, plan, stack)
            calls = replay(self.export(plan, stack, layers_as_nets=True))
            body = {}
            for method, args in calls:
                if method == "Unite":
                    parts = keyed(args[0])["Selections"].split(",")
                    for part in parts:
                        body[part] = body.get(parts[0], parts[0])
            copper = {keyed(args[1])["MaterialValue"] for method, args in calls
                      if method == "CreatePolyline" and keyed(args[1])["Name"] in names}
            self.assertEqual(len(copper), 1)                     # one copper for every turn
            cylinders = {}
            for method, args in calls:
                if method == "CreateCylinder":
                    shape, tag = keyed(args[0]), keyed(args[1])
                    cylinders[tag["Name"]] = (mm(shape["ZCenter"]), mm(shape["Height"]),
                                              tag["MaterialValue"].strip('"'))
            pieces = {name: v for name, v in cylinders.items()
                      if re.fullmatch(r"VIA_.+_L\d+", name)}
            expected = sum(len(p) for p in spans) * (self.d.vias_per_site
                                                     if self.d.via_drill_mm else 1)
            self.assertEqual(len(pieces), expected)
            by_layer = {pl.layer + 1: (tk.layer_net_name(pl), pl) for pl in order}
            for name, (z0, height, material) in pieces.items():
                layer = int(name.rsplit("_L", 1)[1])
                net, pl = by_layer[layer]
                self.assertEqual(body.get(name), net, name)
                self.assertEqual(material, next(iter(copper)).strip('"'))   # and for its barrels
                # the piece is one of the lengths via_barrel_spans gives that layer
                lengths = [(round(low, 6), round(high - low, 6))
                           for pieces_of in spans for p, low, high in pieces_of if p is pl]
                self.assertIn((round(z0, 6), round(height, 6)), lengths, name)
            for winding in plan.windings:
                for kind in ("in", "out"):
                    via = next(v for v in vias if v.winding == winding.name and v.kind == kind)
                    joined = [pl for pl, _, _ in spans[vias.index(via)]]
                    for face, pl in (("TOP", joined[0]), ("BOT", joined[-1])):
                        pin = "PIN_%s_%s_%s" % (winding.name, kind.upper(), face)
                        self.assertIn(pin, cylinders)
                        self.assertEqual(body.get(pin), tk.layer_net_name(pl), pin)
            self.assertEqual(len({body[n] for n in names}), len(names))

    def test_layer_build_solves_capacitance_only_with_a_conducting_core(self):
        plan, stack = self.platform
        path = self.export(plan, stack, layers_as_nets=True, gap_mm=0.0)
        text = path.read_text(encoding="utf-8")
        calls = replay(path)
        methods = [method for method, _ in calls]
        self.assertNotIn("AssignSource", methods)
        self.assertNotIn("AssignSink", methods)
        self.assertEqual(methods.count("AutoIdentifyNets"), 1)
        setups = [args for method, args in calls if method == "InsertSetup"]
        self.assertEqual(len(setups), 1)
        blocks = [item[0] for item in setups[0][1] if isinstance(item, list)]
        self.assertEqual(blocks, ["NAME:Cap"])
        materials = [args[0] for method, args in calls if method == "AddMaterial"]
        conductor = [m for m in materials if m[0] == "NAME:PM_CORE_CONDUCTOR"]
        self.assertEqual(len(conductor), 1)
        self.assertEqual(float(keyed(conductor[0])["conductivity"]), 1e6)
        core_parts = [keyed(args[1]) for method, args in calls
                      if method in ("CreatePolyline", "CreateCylinder", "CreateBox")
                      and re.match(r"(CORE|POLE|LEG)_", keyed(args[1])["Name"])]
        self.assertTrue(core_parts)
        for part in core_parts:
            self.assertEqual(part["MaterialValue"].strip('"'), "PM_CORE_CONDUCTOR", part["Name"])
        order, _ = self.layers(plan, stack)
        for pl in order:
            self.assertIn(tk.layer_net_name(pl), text)
        self.assertIn("%d copper nets plus the core" % len(order), text)
        self.assertNotIn("1A excitations", text)
        # without the core the halves are deleted and nothing else changes kind
        bare = replay(self.export(plan, stack, "bare.py", layers_as_nets=True, include_core=False))
        deleted = [keyed(args[0])["Selections"] for method, args in bare if method == "Delete"]
        self.assertIn("CORE_TOP,CORE_BOT", deleted)
        self.assertNotIn("AssignSource", [method for method, _ in bare])

    def test_expected_matrix_beside_the_script_reduces_to_the_network(self):
        for plan, stack in (self.platform, self.forward, self.three, self.choke):
            path = self.export(plan, stack, "part.py", layers_as_nets=True)
            beside = self.base / "part_expected_layer_matrix.txt"
            self.assertTrue(beside.exists())
            self.assertEqual(sorted(os.listdir(self.base)),
                             ["part.py", "part_expected_layer_matrix.txt"])
            read = tk.read_capacitance_matrix(str(beside))
            order, _ = self.layers(plan, stack)
            # v7.9.1: the estimate carries the core as one net, as the model does
            self.assertEqual(read["names"], [tk.layer_net_name(pl) for pl in order] + ["CORE"])
            self.assertEqual((read["unit"], read["unit_from"], read["form"]),
                             ("pF", "file", "Maxwell"))
            result = tk.reduce_q3d_layer_matrix(str(beside), self.d, plan, stack, core_dims=self.core)
            network = tk.winding_capacitance_network(self.d, plan, stack, core=self.core)
            self.assertEqual(result["fea"]["terminals"], network["terminals"])
            np.testing.assert_allclose(result["fea"]["C_pF"], network["C_pF"], atol=2e-5)
            np.testing.assert_allclose(result["app"]["C_pF"], network["C_pF"], atol=1e-9)
            # equal to the last digit written: the differences read as a plain zero
            self.assertNotRegex(result["report"], r"[-+]0\.0 %")
            self.assertRegex(result["report"], r"(?m) 0\.0 %$")
            os.remove(path)
            os.remove(beside)
            # a model built without its core: no core net, and the far layers stay
            path = self.export(plan, stack, "part.py", layers_as_nets=True, include_core=False)
            read = tk.read_capacitance_matrix(str(beside))
            self.assertEqual(read["names"], [tk.layer_net_name(pl) for pl in order])
            result = tk.reduce_q3d_layer_matrix(str(beside), self.d, plan, stack, core_dims=self.core)
            self.assertIsNone(result["fea"]["core"])
            np.testing.assert_allclose(result["app"]["C_pF"], result["fea"]["C_pF"], atol=2e-5)
            far = tk.stray_capacitances(self.d, plan, stack, self.core)["skip_total_pF"]
            self.assertAlmostEqual(result["fea"]["nonadjacent"]["total_pF"], far, places=5)
            os.remove(path)
            os.remove(beside)
            # the adjacent plates alone, as v7.9.0 wrote the file
            tk.write_q3d_expected_layer_matrix(str(beside), self.d, plan, stack)
            result = tk.reduce_q3d_layer_matrix(str(beside), self.d, plan, stack)
            plates = tk.winding_capacitance_network(self.d, plan, stack)
            np.testing.assert_allclose(result["fea"]["C_pF"], plates["C_pF"], atol=2e-5)
            np.testing.assert_allclose(result["app"]["C_pF"], plates["C_pF"], atol=1e-9)
            os.remove(beside)

    def test_layer_build_is_written_for_four_windings(self):
        # v7.9.0 refused the inductance matrix of this stack (its leakage star did not
        # fit); v7.9.1 solves it, and the capacitance build never depended on it
        W = tk.Winding
        plan = tk.WindingPlan("transformer", [W("P1", "primary", 1), W("P2", "primary", 1),
                                              W("S1", "secondary", 2), W("S2", "secondary", 2)])
        stack = tk.Stackup(["P2", "S2", "S1", "S1", "S2", "P1"], cu_weight="2 oz",
                           dielectric_mm=0.127, er=3.4, tan_d=0.002)
        solved = tk.coupling(self.d, plan, stack, A_L_nH=tk.resolve_A_L_nH(self.mat, self.core),
                             core=self.core)
        self.assertEqual(solved["leakage_form"], "matrix")
        self.assertGreater(np.linalg.eigvalsh(np.array(solved["L_H"]))[0], 0.0)
        path = self.export(plan, stack, "four.py", layers_as_nets=True)
        self.assertTrue(path.exists())
        self.assertTrue((self.base / "four_expected_layer_matrix.txt").exists())
        self.assertGreater(len(replay(path)), 50)


# ------------------------------------------------------------------------------
# the matrix reader
# ------------------------------------------------------------------------------
NETS = ["S1_t1_L01", "P1_t1_L02", "S1_t2_L03", "CORE_TOP"]
MAXWELL_PF = np.array([[60.0, -50.0, -2.0, -3.0],
                       [-50.0, 112.0, -55.0, -1.0],
                       [-2.0, -55.0, 61.5, -4.0],
                       [-3.0, -1.0, -4.0, 20.0]])


def table(names, matrix, sep="\t", fmt="%.9g", lead=True):
    rows = [(sep if lead else "") + sep.join(names)]
    rows += [name + sep + sep.join(fmt % v for v in row) for name, row in zip(names, matrix)]
    return rows


class MatrixReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, lines, encoding="utf-8", newline="\r\n"):
        path = os.path.join(self.tmp.name, "matrix.txt")
        with open(path, "wb") as fh:
            fh.write(newline.join(lines).encode(encoding))
        return path

    def test_indefinite_block_rejected_even_beside_large_unrelated_net(self):
        names = ["P1_t1_L01", "P1_t1_L02", "GND"]
        for own in (99., 99.99):
            c = np.array([[own, -100., 0.], [-100., own, 0.], [0., 0., 1.e10]])
            for scale in (1., 1e-6):
                with self.assertRaisesRegex(ValueError, "negative energy"):
                    tk.read_capacitance_matrix(self.write(["C Units:pF"] + table(names, c * scale)))

    def test_floating_network_shunt_roundoff_is_removed(self):
        names = ["P1_t1_L01", "P1_t1_L02"]
        c = np.array([[99.99999, -100.], [-100., 99.99999]])
        got = tk.read_capacitance_matrix(self.write(table(names, c)))["C_pF"]
        np.testing.assert_allclose(got.sum(axis=1), 0., atol=1e-12)

    def test_full_export_with_units_and_a_conductance_section(self):
        lines = ["DesignVariation:", "Setup1:LastAdaptive", "Problem Type:C",
                 "C Units:fF, G Units:mSie", "Reduce Matrix:Original", "Frequency: 350000 Hz", "",
                 "Capacitance Matrix"] + table(NETS, MAXWELL_PF * 1e3) + [
                 "", "Conductance Matrix"] + table(NETS, MAXWELL_PF * 0.0 + 7.0) + [""]
        read = tk.read_capacitance_matrix(self.write(lines))
        self.assertEqual(read["names"], NETS)
        np.testing.assert_allclose(read["C_pF"], MAXWELL_PF, rtol=1e-9)
        self.assertEqual((read["unit"], read["unit_from"], read["form"]), ("fF", "file", "Maxwell"))
        # the data-table export with the unit spelled out and cells set apart by spaces
        spelled = ["DesignVariation:", "Setup1:LastAdaptive", "Problem Type:C",
                   "C Units:farad, G Units:mSie", "Reduce Matrix:Original", "Frequency: 5.5E+09 Hz",
                   "", "Capacitance Matrix"] + table(NETS, MAXWELL_PF * 1e-12, sep="  ", fmt="%.6E") + [
                   "", "Conductance Matrix"] + table(NETS, MAXWELL_PF * 0.0, sep="  ") + [""]
        read = tk.read_capacitance_matrix(self.write(spelled))
        self.assertEqual((read["unit"], read["unit_from"]), ("farad", "file"))
        np.testing.assert_allclose(read["C_pF"], MAXWELL_PF, rtol=1e-6)

    def test_bare_table_under_a_title_line(self):
        lines = ["PM-FWX-01 layer capacitance, Maxwell form"] + table(NETS, MAXWELL_PF)
        read = tk.read_capacitance_matrix(self.write(lines))
        np.testing.assert_allclose(read["C_pF"], MAXWELL_PF, rtol=1e-9)
        self.assertEqual((read["unit"], read["unit_from"]), ("pF", "assumed"))
        # a board with one copper layer and the core left out is a table of one cell
        single = tk.read_capacitance_matrix(self.write(
            ["C Units:pF", "Capacitance Matrix", "\tP1_t1_L01", "P1_t1_L01\t4.25"]))
        self.assertEqual((single["names"], single["form"]), (["P1_t1_L01"], "Maxwell"))
        self.assertEqual(single["C_pF"].tolist(), [[4.25]])

    def test_unstated_farads_are_recognised_and_an_argument_overrides(self):
        lines = table(NETS, MAXWELL_PF * 1e-12, fmt="%.9e")
        read = tk.read_capacitance_matrix(self.write(lines))
        self.assertEqual((read["unit"], read["unit_from"]), ("F", "assumed"))
        np.testing.assert_allclose(read["C_pF"], MAXWELL_PF, rtol=1e-8)
        told = tk.read_capacitance_matrix(self.write(table(NETS, MAXWELL_PF * 1e-3)), unit="nF")
        self.assertEqual((told["unit"], told["unit_from"]), ("nF", "argument"))
        np.testing.assert_allclose(told["C_pF"], MAXWELL_PF, rtol=1e-8)
        with self.assertRaisesRegex(ValueError, "unit"):
            tk.read_capacitance_matrix(self.write(table(NETS, MAXWELL_PF)), unit="furlongs")

    def test_spice_form_is_converted(self):
        spice = -MAXWELL_PF.copy()
        np.fill_diagonal(spice, MAXWELL_PF.sum(axis=1))        # to the reference
        lines = ["C Units:pF", "Capacitance Matrix"] + table(NETS, spice)
        read = tk.read_capacitance_matrix(self.write(lines))
        self.assertEqual(read["form"], "SPICE")
        np.testing.assert_allclose(read["C_pF"], MAXWELL_PF, rtol=1e-9, atol=1e-9)

    def test_commas_spaces_decimal_commas_and_utf16(self):
        comma = tk.read_capacitance_matrix(self.write(table(NETS, MAXWELL_PF, sep=",")))
        np.testing.assert_allclose(comma["C_pF"], MAXWELL_PF, rtol=1e-9)
        space = tk.read_capacitance_matrix(
            self.write(table(NETS, MAXWELL_PF, sep="   ", lead=False), newline="\n"))
        np.testing.assert_allclose(space["C_pF"], MAXWELL_PF, rtol=1e-9)
        continental = [ln.replace(".", ",") for ln in table(NETS, MAXWELL_PF + 0.25 * np.eye(4))]
        np.testing.assert_allclose(tk.read_capacitance_matrix(self.write(continental))["C_pF"],
                                   MAXWELL_PF + 0.25 * np.eye(4), rtol=1e-9)
        wide = tk.read_capacitance_matrix(
            self.write(["﻿C Units:pF", "Capacitance Matrix"] + table(NETS, MAXWELL_PF),
                       encoding="utf-16-le"))
        self.assertEqual((wide["unit"], wide["unit_from"]), ("pF", "file"))
        np.testing.assert_allclose(wide["C_pF"], MAXWELL_PF, rtol=1e-9)

    def test_what_is_not_a_capacitance_matrix_is_refused(self):
        skew = MAXWELL_PF.copy()
        skew[0, 1] = -40.0
        with self.assertRaisesRegex(ValueError, "symmetric"):
            tk.read_capacitance_matrix(self.write(table(NETS, skew)))
        mixed = MAXWELL_PF.copy()
        mixed[0, 2] = mixed[2, 0] = 30.0
        with self.assertRaisesRegex(ValueError, "mixed signs"):
            tk.read_capacitance_matrix(self.write(table(NETS, mixed)))
        with self.assertRaisesRegex(ValueError, "No capacitance matrix"):
            tk.read_capacitance_matrix(self.write(["Setup1:LastAdaptive", "nothing here", "1 2 3"]))
        with self.assertRaisesRegex(ValueError, "zeros"):
            tk.read_capacitance_matrix(self.write(table(NETS, MAXWELL_PF * 0.0)))
        short = table(NETS, MAXWELL_PF)[:-1]
        with self.assertRaisesRegex(ValueError, "No capacitance matrix"):
            tk.read_capacitance_matrix(self.write(short))


# ------------------------------------------------------------------------------
# the reduction to the winding terminals
# ------------------------------------------------------------------------------
class ReductionTests(_Design):
    SAMPLES = 72000

    def test_invalid_parallel_layer_energy_cannot_appear_as_positive_self_capacitance(self):
        plan = tk.WindingPlan("inductor", [tk.Winding("P1", "primary", 1, 2)])
        stack = tk.Stackup(["P1", "P1"], layer_turns=[1, 1])
        names = ["P1_t1_L01", "P1_t1_L02"]
        c = np.array([[99., -100.], [-100., 99.]])
        with self.assertRaisesRegex(ValueError, "negative energy"):
            tk.reduce_layer_capacitance(names, c, self.d, plan, stack)
        c += np.eye(2)
        self.assertAlmostEqual(tk.reduce_layer_capacitance(names, c, self.d, plan, stack)["seen"]["P1"], 0.)

    def physical(self, order, cores=2, seed=3, reference=True):
        """A full net matrix with every coupling present: neighbours strongly,
        the rest weakly, two core nets, and something to the reference."""
        rng = np.random.default_rng(seed)
        n = len(order) + cores
        c = np.zeros((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                near = j == i + 1 and j < len(order)
                c[i, j] = c[j, i] = rng.uniform(40, 60) if near else rng.uniform(0.1, 3.0)
        to_ref = rng.uniform(0.2, 2.0, n) if reference else np.zeros(n)
        C = -c + np.diag(c.sum(axis=1) + to_ref)
        names = [tk.layer_net_name(pl) for pl in order] + ["CORE_TOP", "CORE_BOT"][:cores]
        return names, C, c, to_ref

    def sampled_energy(self, order, plan, c, to_ref, u, core, profile=True):
        """2W for terminal voltages u: the voltage of every layer sampled around
        the turn, core nets at the potentials that leave them without charge."""
        terminals = [w.name + end for w in plan.windings for end in ("_IN", "_OUT")]
        volt = dict(zip(terminals, u))
        turns = {w.name: w.turns for w in plan.windings}
        phi = (np.arange(self.SAMPLES) + 0.5) / self.SAMPLES * 360.0
        V = []
        for pl in order:
            x = ((phi - pl.rot_deg) / 360.0) % 1.0          # along the turn, from its slit
            if not profile:
                x = np.full_like(x, 0.5)
            s = (pl.turn - 1 + x) / turns[pl.winding]
            V.append(volt[pl.winding + "_IN"] * (1 - s) + volt[pl.winding + "_OUT"] * s)
        V = np.array(V)
        n_l, n = len(order), len(c)

        def energy(v_core):
            total = 0.0
            for i in range(n_l):
                total += to_ref[i] * np.mean(V[i] ** 2)
                for j in range(i + 1, n_l):
                    total += c[i, j] * np.mean((V[i] - V[j]) ** 2)
                for k in range(n_l, n):
                    total += c[i, k] * np.mean((V[i] - v_core[k - n_l]) ** 2)
            for k in range(n_l, n):
                total += to_ref[k] * v_core[k - n_l] ** 2
                for m in range(k + 1, n):
                    total += c[k, m] * (v_core[k - n_l] - v_core[m - n_l]) ** 2
            return total

        m = n - n_l
        if core == "grounded" or m == 0:
            return energy(np.zeros(m))
        # the energy is quadratic in the core potentials: fit it and take its minimum
        base = energy(np.zeros(m))
        unit = np.eye(m)
        grad = np.array([(energy(unit[k]) - energy(-unit[k])) / 2 for k in range(m)])
        hess = np.empty((m, m))
        for a in range(m):
            for b in range(m):
                hess[a, b] = (energy(unit[a] + unit[b]) - energy(unit[a]) - energy(unit[b]) + base) / 2
        hess[np.diag_indices(m)] = [(energy(unit[k]) + energy(-unit[k]) - 2 * base) / 2
                                    for k in range(m)]
        best = -np.linalg.solve(2 * hess, grad)
        return energy(best)

    def test_own_layer_matrix_returns_the_network(self):
        for plan, stack in (self.platform, self.forward, self.three, self.choke, self.spaced):
            own = tk.layer_capacitance_matrix(self.d, plan, stack)
            np.testing.assert_allclose(own["C_pF"].sum(axis=1), 0.0, atol=1e-9)
            reduced = tk.reduce_layer_capacitance(own["names"], own["C_pF"], self.d, plan, stack)
            network = tk.winding_capacitance_network(self.d, plan, stack)
            np.testing.assert_allclose(reduced["C_pF"], network["C_pF"], rtol=1e-9, atol=1e-9)
            caps = tk.winding_capacitances(self.d, plan, stack)
            for name, value in caps["self"].items():
                self.assertAlmostEqual(reduced["seen"][name], value["C_self_pF"], places=6)
            for pair, value in caps["C_pairs_pF"].items():
                self.assertAlmostEqual(reduced["seen"][pair], value, places=6)
            if caps.get("C_iso_pF") is not None and "barrier" in reduced["seen"]:
                self.assertAlmostEqual(reduced["seen"]["barrier"], caps["C_iso_pF"], places=6)

    def test_reduction_holds_the_stored_energy_for_any_terminal_voltages(self):
        rng = np.random.default_rng(11)
        for plan, stack in (self.platform, self.three, self.choke):
            order, _ = self.layers(plan, stack)
            names, C, c, to_ref = self.physical(order)
            for core in ("floating", "grounded"):
                reduced = tk.reduce_layer_capacitance(names, C, self.d, plan, stack, core=core)
                for key, profile in (("C_pF", True), ("C_mean_pF", False)):
                    for _ in range(3):
                        u = rng.uniform(-1, 1, len(reduced["terminals"]))
                        want = self.sampled_energy(order, plan, c, to_ref, u, core, profile)
                        got = float(u @ reduced[key] @ u)
                        self.assertAlmostEqual(got / want, 1.0, delta=5e-5,
                                               msg="%s %s %s" % (key, core, names[0]))

    def test_both_reductions_put_the_same_charge_on_every_winding(self):
        for plan, stack in (self.platform, self.three):
            order, _ = self.layers(plan, stack)
            names, C, _, _ = self.physical(order, seed=5)
            for core in ("floating", "grounded"):
                r = tk.reduce_layer_capacitance(names, C, self.d, plan, stack, core=core)
                turn_profile, mean = r["C_pF"], r["C_mean_pF"]
                self.assertGreater(np.abs(turn_profile - mean).max(), 0.1)     # they do differ
                for k in range(len(plan.windings)):
                    np.testing.assert_allclose(turn_profile[2 * k] + turn_profile[2 * k + 1],
                                               mean[2 * k] + mean[2 * k + 1], atol=1e-9)
                for key in r["seen"]:
                    if key == "barrier" or isinstance(key, tuple):
                        self.assertAlmostEqual(r["seen"][key], r["seen_mean"][key], places=9)

    def test_core_and_reference_terms(self):
        plan, stack = self.platform
        order, _ = self.layers(plan, stack)
        names, C, c, to_ref = self.physical(order, reference=False)
        floating = tk.reduce_layer_capacitance(names, C, self.d, plan, stack)
        # nothing reaches the reference: a floating core leaves the terminals floating too
        np.testing.assert_allclose(floating["C_pF"].sum(axis=1), 0.0, atol=1e-9)
        self.assertEqual(floating["core"]["nets"], ["CORE_TOP", "CORE_BOT"])
        self.assertAlmostEqual(floating["core"]["total_pF"], c[:len(order), len(order):].sum(), places=9)
        self.assertAlmostEqual(floating["reference"]["total_pF"], 0.0, places=9)
        grounded = tk.reduce_layer_capacitance(names, C, self.d, plan, stack, core="grounded")
        self.assertAlmostEqual(sum(grounded["to_reference_pF"].values()),
                               c[:len(order), len(order):].sum(), places=9)
        self.assertEqual(grounded["core"]["treated_as"], "grounded")
        # a chassis net is the reference: the terminals reach it
        chassis = np.zeros((len(names) + 1, len(names) + 1))
        chassis[:-1, :-1] = C
        chassis[:len(order), -1] = chassis[-1, :len(order)] = -0.5
        chassis[np.diag_indices(len(names) + 1)] += np.r_[np.full(len(order), 0.5), 0, 0,
                                                         0.5 * len(order)]
        with_chassis = tk.reduce_layer_capacitance(names + ["CHASSIS"], chassis, self.d, plan, stack)
        self.assertEqual(with_chassis["reference"]["nets"], ["CHASSIS"])
        self.assertAlmostEqual(with_chassis["reference"]["total_pF"], 0.5 * len(order), places=9)
        self.assertGreater(sum(with_chassis["to_reference_pF"].values()), 0.1)
        # a core net that couples to nothing changes nothing
        idle = np.zeros((len(names) + 1, len(names) + 1))
        idle[:-1, :-1] = C
        alone = tk.reduce_layer_capacitance(names + ["CORE_SPARE"], idle, self.d, plan, stack)
        np.testing.assert_allclose(alone["C_pF"], floating["C_pF"], atol=1e-9)
        # neighbours and the rest are told apart
        self.assertEqual(len(floating["interfaces"]), len(order) - 1)
        far = sum(c[i, j] for i in range(len(order)) for j in range(i + 2, len(order)))
        self.assertAlmostEqual(floating["nonadjacent"]["total_pF"], far, places=9)

    def test_nets_are_matched_by_name_whatever_their_order(self):
        plan, stack = self.platform
        order, _ = self.layers(plan, stack)
        names, C, _, _ = self.physical(order, seed=9)
        straight = tk.reduce_layer_capacitance(names, C, self.d, plan, stack)
        shuffle = np.random.default_rng(2).permutation(len(names))
        moved = tk.reduce_layer_capacitance([names[k] for k in shuffle], C[np.ix_(shuffle, shuffle)],
                                            self.d, plan, stack)
        np.testing.assert_allclose(moved["C_pF"], straight["C_pF"], atol=1e-9)
        self.assertEqual(moved["unchecked_names"], [])
        # names that carry the layer number alone are taken from this design, and said so
        plain = ["Net_L%d" % (pl.layer + 1) for pl in order] + names[len(order):]
        loose = tk.reduce_layer_capacitance(plain, C, self.d, plan, stack)
        np.testing.assert_allclose(loose["C_pF"], straight["C_pF"], atol=1e-9)
        self.assertEqual(loose["unchecked_names"], plain[:len(order)])
        for wrong, message in (
                (names[:1] + ["P9_t1_L02"] + names[2:], "does not belong"),
                (names[:1] + ["P1_t4_L02"] + names[2:], "does not belong"),
                (names[:-1] + ["BUSBAR"], "not recognised"),
                (names[:2] + ["X_L02"] + names[3:], "Two nets claim layer 2"),
                (names[:2] + ["S1_t2_L30"] + names[3:], "one net for every copper layer")):
            with self.assertRaisesRegex(ValueError, message):
                tk.reduce_layer_capacitance(wrong, C, self.d, plan, stack)
        with self.assertRaisesRegex(ValueError, "one net for every copper layer"):
            keep = [k for k in range(len(names)) if k != 4]
            tk.reduce_layer_capacitance([names[k] for k in keep], C[np.ix_(keep, keep)],
                                        self.d, plan, stack)
        # the matrix of a one-net-per-winding solve is named for what it is
        with self.assertRaisesRegex(ValueError, "one net per winding \\(P1, S1\\)"):
            tk.reduce_layer_capacitance(["P1", "S1"], np.array([[5.0, -5.0], [-5.0, 5.0]]),
                                        self.d, plan, stack)
        with self.assertRaisesRegex(ValueError, "floating"):
            tk.reduce_layer_capacitance(names, C, self.d, plan, stack, core="tied")
        with self.assertRaisesRegex(ValueError, "square"):
            tk.reduce_layer_capacitance(names, C[:-1], self.d, plan, stack)

    def test_capacitors_carry_the_names_of_the_ltspice_network(self):
        plan, stack = self.three
        order, _ = self.layers(plan, stack)
        names, C, _, _ = self.physical(order, seed=4)
        r = tk.reduce_layer_capacitance(names, C, self.d, plan, stack)
        listed = {cap["name"]: cap for cap in r["capacitors"]}
        self.assertEqual(len(listed), 15)                       # six terminals, every pair
        self.assertEqual(listed["C_P1"]["nodes"], ("P1_IN", "P1_OUT"))
        self.assertEqual(listed["C_P1i_S2o"]["nodes"], ("P1_IN", "S2_OUT"))
        self.assertEqual(listed["C_S1o_S2i"]["nodes"], ("S1_OUT", "S2_IN"))
        t = r["terminals"]
        for cap in r["capacitors"]:
            i, j = t.index(cap["nodes"][0]), t.index(cap["nodes"][1])
            self.assertAlmostEqual(cap["pF"], -r["C_pF"][i, j], places=12)
            self.assertAlmostEqual(cap["mean_pF"], -r["C_mean_pF"][i, j], places=12)

    def test_report_says_what_was_read_and_what_was_assumed(self):
        plan, stack = self.platform
        order, _ = self.layers(plan, stack)
        names, C, _, _ = self.physical(order, seed=6)
        path = self.base / "from_q3d.txt"
        path.write_text("\n".join(["hand-built 13-net model"] + table(names, C)) + "\n",
                        encoding="utf-8")
        result = tk.reduce_q3d_layer_matrix(str(path), self.d, plan, stack)
        report = result["report"]
        self.assertEqual(result["source"]["nets"], len(names))
        self.assertIn("from_q3d.txt: %d nets, Maxwell form, values in pF" % len(names), report)
        self.assertIn("ASSUMED", report)
        self.assertIn("Core: CORE_TOP, CORE_BOT, left floating.", report)
        for heading in ("Adjacent copper layers, pF", "layers to the core, total",
                        "Capacitors between the winding terminals, pF",
                        "The same with every layer at its mean voltage, pF",
                        "Seen from outside, pF", "Each terminal to the reference, pF"):
            self.assertIn(heading, report)
        self.assertNotIn("-0.0 %", report)
        self.assertNotIn("-0.000", report)
        self.assertEqual(report, tk.layer_capacitance_report(result))
        grounded = tk.reduce_q3d_layer_matrix(str(path), self.d, plan, stack, core="grounded",
                                              unit="pF")
        self.assertIn("made part of the reference", grounded["report"])      # v7.10.1 wording
        self.assertNotIn("ASSUMED", grounded["report"])
        # the same table in fF with no unit stated: read as the unit that fits, and said so
        other = self.base / "in_fF.txt"
        other.write_text("\n".join(["hand-built 13-net model"] + table(names, C * 1e3)) + "\n",
                         encoding="utf-8")
        self.assertEqual(tk.read_capacitance_matrix(str(other))["unit_from"], "assumed")
        fitted = tk.reduce_q3d_layer_matrix(str(other), self.d, plan, stack)
        self.assertEqual((fitted["source"]["unit"], fitted["source"]["unit_from"]),
                         ("fF", "fitted"))
        np.testing.assert_allclose(fitted["fea"]["C_pF"], result["fea"]["C_pF"], rtol=1e-6)
        self.assertIn("NOT STATED in the file", fitted["report"])
        told = tk.reduce_q3d_layer_matrix(str(other), self.d, plan, stack, unit="pF")
        self.assertEqual(told["source"]["unit_from"], "argument")       # an argument is not second-guessed
        self.assertGreater(told["fea"]["seen"]["barrier"], 100 * result["fea"]["seen"]["barrier"])

    def test_figures_and_tables_draw_from_the_result(self):
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        import planar_magnetics_visuals as vis
        for plan, stack in (self.platform, self.three, self.choke):
            order, _ = self.layers(plan, stack)
            names, C, _, _ = self.physical(order, seed=8)
            path = self.base / "m.txt"
            path.write_text("\n".join(["C Units:pF", "Capacitance Matrix"] + table(names, C)) + "\n",
                            encoding="utf-8")
            result = tk.reduce_q3d_layer_matrix(str(path), self.d, plan, stack)
            report = Figure(figsize=(10, 5))
            self.assertIs(tk.render_q3d_layer_fig(report, result), result)
            FigureCanvasAgg(report).draw()
            colors = tk.winding_colors(plan)
            shown = Figure(figsize=(10.9, 4.0))
            vis.figure_q3d_layers(shown, result, colors)
            FigureCanvasAgg(shown).draw()
            summary = vis.summarize_q3d_layers(result, plan, colors)
            self.assertIsNone(summary["badge"])                  # a comparison, not a verdict
            self.assertTrue(2 <= len(summary["tiles"]) <= 5)
            text = " ".join(str(tile["value"]) + " " + str(tile["sub"]) for tile in summary["tiles"])
            if "barrier" in result["fea"]["seen"]:
                self.assertIn("%.1f pF" % result["fea"]["seen"]["barrier"], text)
            self.assertIn("%.1f pF" % result["fea"]["core"]["total_pF"], text)
            try:
                import planar_magnetics_dialogs as dialogs
            except ImportError:                                  # no tkinter on this machine
                continue
            metrics, tables = dialogs._report_data("q3d", result)
            self.assertEqual(metrics[0][0], "Adjacent layers, Q3D")
            # the toolkit's own matrix read back: every difference is a plain zero
            own = self.base / "own.txt"
            tk.write_q3d_expected_layer_matrix(str(own), self.d, plan, stack)
            same = tk.reduce_q3d_layer_matrix(str(own), self.d, plan, stack)
            shown_text = " ".join(str(tile["value"]) + " " + str(tile["sub"])
                                  for tile in vis.summarize_q3d_layers(same, plan, colors)["tiles"])
            cells = " ".join(str(cell) for _, _, rows_ in dialogs._report_data("q3d", same)[1]
                             for row in rows_ for cell in row)
            for text in (shown_text, cells):
                self.assertNotRegex(text, r"[-+]0\.0 ?%")
            self.assertIn("0.0 %", cells)
            titles = [title for title, _, _ in tables]
            self.assertEqual(len(titles), 5)
            rows = dict(zip(titles, (rows for _, _, rows in tables)))
            self.assertEqual(len(rows["Adjacent copper layers"]), len(order))      # pairs + sum
            capacitors = rows["Capacitors between the winding terminals, voltage rising around each turn"]
            self.assertEqual([row[0] for row in capacitors],
                             [cap["name"] for cap in result["fea"]["capacitors"]])


if __name__ == "__main__":
    unittest.main()

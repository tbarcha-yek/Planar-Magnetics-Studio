"""Check the emitted circuit as an electrical network, without AEDT."""

import importlib.util
import unittest
from unittest.mock import Mock

import numpy as np

from planar_magnetics_foil_circuit import circuit_netlist
from planar_magnetics_foil_aedt import attach_foil_netlist


def fixture():
    # PM_FWX_01. The physical order is deliberately different from the net order.
    foils = []
    for side, turns in [("P1", [[2], [4], [6], [8], [10]]),
                        ("S1", [[1, 5, 9], [3, 7, 11]])]:
        for turn, layers in enumerate(turns, 1):
            foils.extend(dict(layer=n, port="Source_L%02d" % n, winding=side, turn=turn)
                         for n in layers)
    return dict(peak_A=1., frequency_hz=500000., drive="S1",
                foils=sorted(foils, key=lambda f: f["layer"]))


def solve_cards(case, z):
    """Solve the emitted SPH topology by nodal analysis, with one Z port per foil."""
    ports = ["L" + f["port"] for f in case["foils"]]
    cards = [s.split() for s in circuit_netlist(case).splitlines() if s and s[0] not in "*."]
    nodes = sorted({n for card in cards for n in card[1:3]} - {"0"})
    incidence = np.zeros((len(nodes), len(ports)))
    injected = np.zeros(len(nodes))
    for name, start, end, *args in cards:
        for sign, node in [(1, start), (-1, end)]:
            if node == "0":
                continue
            row = nodes.index(node)
            if name.startswith("I"):
                injected[row] -= sign * float(args[2])
            else:
                incidence[row, ports.index(name)] += sign
    admittance = np.linalg.solve(z, incidence.T)
    return admittance @ np.linalg.solve(incidence @ admittance, injected)


class FoilCircuitTests(unittest.TestCase):
    def test_foil_routing(self):
        case = fixture()
        netlist = circuit_netlist(case)
        self.assertEqual(netlist, circuit_netlist(dict(case, foils=case["foils"][::-1])))
        self.assertTrue(netlist.endswith(".end\n"))
        cards = [s for s in netlist.splitlines() if s and s[0] not in "*."]
        self.assertEqual(cards, [
            "I1 0 net_1 SIN (0 0 500000 0 0 0)",
            "LSource_L02 net_1 net_2 1 Winding",
            "LSource_L04 net_2 net_3 1 Winding",
            "LSource_L06 net_3 net_4 1 Winding",
            "LSource_L08 net_4 net_5 1 Winding",
            "LSource_L10 net_5 0 1 Winding",
            "I2 0 net_6 SIN (0 1 500000 0 0 0)",
            "LSource_L01 net_6 net_7 1 Winding",
            "LSource_L05 net_6 net_7 1 Winding",
            "LSource_L09 net_6 net_7 1 Winding",
            "LSource_L03 net_7 0 1 Winding",
            "LSource_L07 net_7 0 1 Winding",
            "LSource_L11 net_7 0 1 Winding",
        ])

    def test_open_parallel_foils_can_circulate(self):
        # Solve a small coupled network from the cards. Include dummy gaps
        # in layer numbering and a third winding so a shared path would show.
        case = dict(peak_A=.75, frequency_hz=600000., drive="B", foils=[
            dict(layer=n, winding=side, turn=t, port="W%d" % n)
            for n, side, t in [(1, "A", 1), (3, "A", 1), (4, "B", 1), (8, "C", 1)]])
        # A passive synthetic impedance with unequal couplings to the drive.
        z = np.eye(4) + 1j * np.outer([1, 2, 3, 4], [1, 2, 3, 4])
        currents = solve_cards(case, z)
        self.assertAlmostEqual(currents[2], .75)
        self.assertAlmostEqual(currents[3], 0)
        self.assertAlmostEqual(currents[0], -currents[1])
        self.assertGreater(abs(currents[0].imag), .01)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Ring fields require SciPy")
    def test_nodal_solve_against_pm_fwx_01_field_network(self):
        from benchmark_winding_field import TRANSFORMER, load_design
        from planar_magnetics_foil_prediction import predict_foils

        design = load_design(TRANSFORMER)
        # Convert Studio's common circulation basis to physical dot directions.
        sense = np.diag([-1, 1] * 5 + [-1])
        z = sense @ design.matrix(500, "rings")["branch"]["Z_ohm"] @ sense
        for drive in ("P1", "S1"):
            rows = predict_foils(design.geometry, design.plan, design.stack, core=design.core,
                                 mat=design.material, gap_mm=design.gap_mm, t_adh_um=design.adhesive_um,
                                 frequency_hz=5e5, temp_C=100., drive=drive, peak_A=1.)
            expected = [complex(row["real_A_peak"], row["imag_A_peak"]) for row in rows]
            np.testing.assert_allclose(solve_cards(dict(fixture(), drive=drive), z),
                                       expected, rtol=0, atol=1e-8)

    def test_invalid_input(self):
        for args in [dict(frequency_hz=float("nan")), dict(peak_A=float("inf")),
                     dict(peak_A=0), dict(drive="missing"), dict(foils=[])]:
            with self.assertRaises(ValueError):
                circuit_netlist(dict(fixture(), **args))
        for invalid in [dict(layer=2), dict(port="source_L02"), dict(port="a\n.end"),
                        dict(turn=0), dict(turn=4), dict(winding="")]:
            case = fixture()
            case["foils"][0].update(invalid)
            with self.assertRaises(ValueError):
                circuit_netlist(case)

    def test_native_attach_signatures_and_rejection(self):
        module = Mock()
        attach_foil_netlist(module, "drawing.sph", ["I781", "I402"])
        module.EditExternalCircuit.assert_called_once_with("drawing.sph", ["I781", "I402"], [1, 1], [], [])
        module.EditExternalCircuit.side_effect = [TypeError("expected 3 arguments"), None]
        attach_foil_netlist(module, "drawing.sph", ["I781"])
        module.EditExternalCircuit.assert_called_with("drawing.sph", ["I781"], [1])
        module.EditExternalCircuit.side_effect = None
        module.EditExternalCircuit.return_value = False
        with self.assertRaises(RuntimeError):
            attach_foil_netlist(module, "drawing.sph", ["I781"])

    def test_com_arity_only_retries_on_bad_argument_count(self):
        module = Mock()
        arity = RuntimeError("Wrong COM argument count")
        arity.ErrorCode = -2147352562
        module.EditExternalCircuit.side_effect = [arity, None]
        attach_foil_netlist(module, "drawing.sph", ["I781"])
        module.EditExternalCircuit.assert_called_with("drawing.sph", ["I781"], [1])
        module.reset_mock()
        module.EditExternalCircuit.side_effect = RuntimeError("Import refused")
        with self.assertRaisesRegex(RuntimeError, "Import refused"):
            attach_foil_netlist(module, "drawing.sph", ["I781"])
        self.assertEqual(module.EditExternalCircuit.call_count, 1)

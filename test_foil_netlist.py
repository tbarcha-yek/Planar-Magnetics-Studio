"""Electrical checks on AEDT's exported Maxwell Circuit file before attachment."""
import unittest

from planar_magnetics_foil_circuit import circuit_netlist
from planar_magnetics_foil_netlist import check_schematic_netlist
from test_foil_circuit import fixture


REFERENCE = circuit_netlist(fixture())

# Synthetic circuit in the format of the ACT unittests/reference_circuit.sph.
# Deliberately reorder all the windings and both source names and renumber nets.
EXPORTED = """* 0;circuit_2468.ckt
* Project: example.aedt
* Design: PM Foils
*BeginParamDef
*EndParamDef

*begin toplevel circuit
LSource_L03 net_14 0 1 Winding
LSource_L09 net_31 net_14 1 Winding
LSource_L08 net_41 net_22 1 Winding
I1143 0 net_31 SIN (0 1 500000 0 0 0)
LSource_L04 net_33 net_19 1 Winding
LSource_L10 net_22 0 1 Winding
LSource_L11 net_14 0 1 Winding
LSource_L02 net_81 net_33 1 Winding
LSource_L01 net_31 net_14 1 Winding
LSource_L05 net_31 net_14 1 Winding
I1130 0 net_81 SIN (0 0 500000 0 0 0)
LSource_L07 net_14 0 1 Winding
LSource_L06 net_19 net_41 1 Winding
*end toplevel circuit
.end
"""


class FoilNetlistTests(unittest.TestCase):
    def test_order_and_node_labels_do_not_matter(self):
        self.assertEqual(check_schematic_netlist(REFERENCE, EXPORTED), ["I1143", "I1130"])
        self.assertEqual(check_schematic_netlist(REFERENCE, REFERENCE), ["I1", "I2"])
        for peak, frequency in (("1000mA", "500kHz"), ("+1.0e0A", "0.5MHz"),
                                ("1000000uA", ".5meg"), ("1", "5e5")):
            with self.subTest(peak=peak, frequency=frequency):
                exported = EXPORTED.replace("SIN (0 1 500000 0 0 0)",
                                            "sin(0A, %s, %s, 0s, 0, 0deg)" % (peak, frequency))
                exported = "\ufeff" + exported.replace("\n", "\r\n")
                self.assertEqual(check_schematic_netlist(REFERENCE, exported), ["I1143", "I1130"])

    def test_one_side_and_multiwinding_with_gapped_layer_numbers(self):
        foils = [dict(layer=n, port="Source_L%02d" % n, winding=w, turn=t)
                 for n, w, t in ((1, "X", 1), (2, "X", 2), (4, "Y", 1),
                                 (9, "Y", 1), (10, "Z", 1), (11, "A", 1))]
        for count in (1, 2, 6):
            case = dict(foils=foils[:count], drive="X", peak_A=.25, frequency_hz=400e3)
            ref = circuit_netlist(case)
            renamed = ref.replace("net_", "node_").replace("I1 ", "I778 ")
            self.assertEqual(check_schematic_netlist(ref, renamed),
                             ["I778", "I2", "I3", "I4"] if count == 6 else ["I778"])

    def test_split_short_inverted_missing_or_duplicate(self):
        for old, new in (
                ("LSource_L05 net_31 net_14", "LSource_L05 net_31 net_44"),
                ("LSource_L05 net_31 net_14", "LSource_L05 net_14 net_31"),
                ("LSource_L03 net_14 0", "LSource_L03 0 net_14"),
                ("net_14", "net_22"),  # merge between P and S
                ("net_14", "net_31"),  # bypass turn 1
                ("net_31", "net_19"),  # connect to the wrong drive
                ("LSource_L08", "LSource_L03"),
                ("LSource_L03", "LSource_L33"),
                ("LSource_L03", "*LSource_L03"),
                ("1 Winding", "2 Winding"),
                ("1 Winding", "1"),
                ("I1143 0 net_31", "I1143 net_31 0"),
                ("I1143", "*I1143"), ("I1130", "*I1130"),
                ("I1143", "I1130"), ("I1130 0 net_81", "I999 0 net_31"),
                ("I1130 0 net_81", "I1130 0 net_404")):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                check_schematic_netlist(REFERENCE, EXPORTED.replace(old, new))

    def test_reject_unsupported_cards_and_incomplete_export(self):
        for line in ("R1 0 net_31 1e3", "LExtra 0 net_33 1 Winding",
                     "I50 0 net_31 SIN(0 1 500000 0 0 0)",
                     "V13 0 net_31 0", ".include other.cir", ".end"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                check_schematic_netlist(REFERENCE, EXPORTED.replace(".end", line+"\n.end"))
        for invalid in (EXPORTED.replace(".end", ""), EXPORTED + "R10 net_7 0 1\n", "", ".end"):
            with self.assertRaises(ValueError):
                check_schematic_netlist(REFERENCE, invalid)

    def test_reject_changes_to_sources_or_units(self):
        for expr in ("SIN (0 0 500000 0 0 0)", "SIN (0 -1 500000 0 0 0)",
                     "SIN (0 1 500MHz 0 0 0)", "SIN (0 1Hz 500000 0 0 0)",
                     "SIN (0 1 500000 0 0 90)", "SIN (.01 1 500000 0 0 0)",
                     "SIN (0 1 500000 1e-9 0 0)", "SIN (0 1 500000 0 1 0)",
                     "SIN (0 1 500000 0 0)", "SIN (0 1 .5M 0 0 0)",
                     "SIN (0 1e999 500000 0 0 0)", "SIN (0 1 500000 0 0 nan)",
                     "SIN (0 {x} 500000 0 0 0)", "PULSE (0 1 500000 0 0 0)"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                check_schematic_netlist(REFERENCE, EXPORTED.replace("SIN (0 1 500000 0 0 0)", expr))
        for tiny in ("1e-15", "1e-999"):
            with self.subTest(tiny=tiny), self.assertRaises(ValueError):
                check_schematic_netlist(REFERENCE, EXPORTED.replace("0 0 500000", "0 %s 500000" % tiny))

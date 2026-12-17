"""Check the reference drawing against the exact schematic sent to AEDT."""

import unittest
from xml.etree import ElementTree as ET

from planar_magnetics_foil_circuit import schematic_pages
from planar_magnetics_foil_preview import schematic_svg
from test_foil_circuit import fixture


NS = "{http://www.w3.org/2000/svg}"


class PreviewTests(unittest.TestCase):
    def test_foil_connections_follow_the_native_layout(self):
        case = dict(fixture(), temp_C=100)
        pages = schematic_pages(case)
        root = ET.fromstring(schematic_svg(case, pages))
        groups = root.findall(NS+"g")
        self.assertEqual(len(groups), 2)
        self.assertIn("500 kHz   ·   100 °C", list(root.itertext()))
        for page, group in zip(pages, groups):
            texts = [t.text for t in group.findall(NS+"text")]
            self.assertIn(page["winding"], texts)
            self.assertIn("Driven" if page["winding"] == "S1" else "Nominally open", texts)
            self.assertIn("ISin   ·   %g A peak" % page["peak_A"], texts)
            for coil in page["coils"]:
                self.assertEqual(texts.count(coil["port"]), 1)
                self.assertEqual(texts.count("TURN %d" % coil["turn"]), 1)
            # Every native wire endpoint must survive the same Y-flipped
            # affine transform, including intermediate branch junctions.
            lines = group.findall(NS+"line")
            self.assertEqual(len(lines), len(page["wires"]) + 4)  # ground symbol
            shift = None
            for wire, line in zip(page["wires"], lines):
                for i, (x, y) in enumerate(wire, 1):
                    dx = float(line.attrib[f"x{i}"]) - x * 10
                    dy = float(line.attrib[f"y{i}"]) + y * 10
                    shift = shift or (dx, dy)
                    self.assertEqual(shift, (dx, dy))

    def test_winding_names_are_text_and_blanks_keep_their_numbers(self):
        name = "Aux <sense> & output"
        case = dict(frequency_hz=500., drive=name, peak_A=.125, foils=[
            dict(winding=name, layer=3, port="Source_L03", turn=1)])
        root = ET.fromstring(schematic_svg(case, schematic_pages(case)))
        labels = list(root.itertext())
        for value in (name, "500 Hz", "Source_L03", "ISin   ·   0.125 A peak"):
            self.assertIn(value, labels)
        self.assertNotIn("Source_L01", labels)
        self.assertEqual(len(root.findall(NS+"g")), 1)


if __name__ == "__main__":
    unittest.main()

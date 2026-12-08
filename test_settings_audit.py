"""Preflight should check the winding arrangement that the desktop wizard will open."""
from pathlib import Path
from unittest.mock import patch
import copy
import json
import unittest

import planar_magnetics_studio as studio


class SettingsPreflightTests(unittest.TestCase):
    def setUp(self):
        self.design = json.loads((Path(__file__).resolve().parent /
                                  "ER23_5T_2T_example.json").read_text(encoding="utf-8"))

    def test_default_assignment_checked_before_accepting_design(self):
        # Seven turns overrun the board-bearing arc of the via ring (v7.6: six
        # now fit, because the board beside each leg tip is modelled).
        self.design["winding"]["windings"][0]["turns"] = 7
        self.design["stack"].pop("layers")
        self.design["stack"].pop("layer_turns")
        without = studio.validate_settings(self.design)
        self.design["stack"]["layers"] = ["P1"] * 7 + ["S1"] * 4
        self.assertEqual(without, studio.validate_settings(self.design))
        self.assertIn("slot", " ".join(without).lower())

    def test_omitted_assignment_still_supports_valid_design(self):
        del self.design["stack"]["layers"]
        del self.design["stack"]["layer_turns"]
        self.assertEqual(studio.validate_settings(self.design), [])

    def test_external_winding_list_restores_in_named_wizard_order(self):
        self.design["winding"]["windings"].reverse()
        self.design["stack"].update(layers=None, layer_turns=None)
        with patch.object(studio, "assemble_stack3d", wraps=studio.assemble_stack3d) as check:
            self.assertEqual(studio.validate_settings(self.design), [])
            _, plan, stack = check.call_args.args
        self.assertEqual([w.name for w in plan.windings], ["P1", "S1"])
        self.assertEqual(stack.layer_windings, ["P1"] * 5 + ["S1"] * 4)

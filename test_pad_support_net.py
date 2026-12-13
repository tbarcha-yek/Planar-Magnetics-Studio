"""The transient support geometry must never acquire a winding net."""
import unittest
from types import SimpleNamespace

from planar_magnetics_pad_layout_aedt import _pp_insulator_net_assignment


class Net:
    def __init__(self, name=None):
        self.name = name

    def IsNull(self):
        return self.name is None

    def GetName(self):
        return self.name


class SupportNetTests(unittest.TestCase):
    def setUp(self):
        self.isolated = Net("PM_Outline")
        self.missing = Net()
        self.edb = SimpleNamespace(Cell=SimpleNamespace(Net=SimpleNamespace(
            FindByName=lambda layout, name: self.missing)))

    def polygon(self, refused=(), unexpected=None, reject_restore=False):
        shape = SimpleNamespace(net=self.isolated, history=[])
        def set_net(net):
            shape.history.append(net)
            if net is self.isolated and reject_restore:
                return False
            if net in refused:
                shape.net = unexpected  # Native failure may occur after mutation.
                if net is None:
                    raise TypeError("The CLR null overload was rejected.")
                return False
            shape.net = net
            return True
        shape.SetNet = set_net
        shape.GetNet = lambda: shape.net
        return shape

    def assign(self, shapes):
        return _pp_insulator_net_assignment(self.edb, None, self.isolated, shapes)

    def test_verified_typed_null_on_outline_resin_and_ferrite(self):
        shapes = [self.polygon() for _ in range(3)]
        self.assertIn("no electrical net", self.assign(shapes))
        for s in shapes:
            self.assertIs(s.GetNet(), self.missing)
            self.assertEqual(s.history, [self.missing])

    def test_clr_null_after_restoring_partial_failed_assignment(self):
        shapes = [self.polygon(), self.polygon([self.missing])]
        self.assertIn("no electrical net", self.assign(shapes))
        self.assertTrue(all(s.GetNet() is None for s in shapes))
        self.assertEqual(shapes[0].history, [self.missing, self.isolated, None])

    def test_false_and_exception_restore_same_named_isolation(self):
        winding = Net("P1")
        shapes = [self.polygon(), self.polygon([self.missing, None], winding), self.polygon()]
        self.assertIn("isolated net PM_Outline", self.assign(shapes))
        self.assertTrue(all(s.GetNet() is self.isolated for s in shapes))

    def test_unrestorable_winding_assignment_stops_export(self):
        p = self.polygon([self.missing, None], Net("P1"), reject_restore=True)
        with self.assertRaisesRegex(RuntimeError, "restoring the insulating net"):
            self.assign([p])

    def test_success_with_unchanged_net_uses_isolated_fallback(self):
        shape = self.polygon()
        shape.SetNet = lambda net: True
        self.assertIn("isolated net", self.assign([shape]))
        self.assertIs(shape.GetNet(), self.isolated)


if __name__ == "__main__":
    unittest.main()

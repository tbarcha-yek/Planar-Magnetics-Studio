"""Offline geometry regressions. Does not require AEDT."""
from __future__ import division
import math
import unittest

import core


def field(obj, key):
    return obj[obj.index(key + ":=") + 1]


def mm(x):
    if not x.endswith("mm"):
        raise ValueError("Length unit")
    return float(x[:-2])


class Modeler(object):
    def __init__(self):
        self.plates = {}
        self.poles = {}
        self.solids = set(["Foil_L01"])
        self.regions = {}
        self.probes = {}

    def GetObjectsInGroup(self, group):
        assert group == "Solids"
        return list(self.solids)

    def CreatePolyline(self, params, attrs):
        assert field(attrs, "MaterialValue") == '"PM_FERRITE"'
        assert field(params, "IsPolylineClosed") and field(params, "IsPolylineCovered")
        points = [tuple(mm(field(row, axis)) for axis in "XYZ") for row in params[5][1:]]
        assert points[0] == points[-1]
        assert len(set(p[2] for p in points)) == 1
        # Area from the chord polygon plus signed circular segments.
        area = 0.
        start = 0
        for op in params[6][1:]:
            assert field(op, "StartIndex") == start
            length = field(op, "NoOfPoints")
            a, b = points[start], points[start + length - 1]
            area += (a[0]*b[1]-b[0]*a[1])/2
            if field(op, "SegmentType") == "Arc":
                assert length == 3 and field(op, "NoOfSegments") == "0"
                mid = points[start + 1]
                span = math.hypot(b[0]-a[0], b[1]-a[1])
                sag = math.hypot(mid[0]-(a[0]+b[0])/2, mid[1]-(a[1]+b[1])/2)
                radius = span**2/(8*sag)+sag/2
                assert min(abs(radius-.8), abs(radius-10.1)) < 1.e-6
                theta = 4*math.atan2(2*sag, span)
                cross = (mid[0]-a[0])*(b[1]-a[1])-(mid[1]-a[1])*(b[0]-a[0])
                area += math.copysign(radius**2*(theta-math.sin(theta))/2, cross)
            else:
                assert length == 2 and field(op, "SegmentType") == "Line"
            start += length - 1
        assert start == len(points) - 1
        self.plates[field(attrs, "Name")] = (abs(area), points)

    def SweepAlongVector(self, selection, params):
        obj = field(selection, "Selections")
        assert obj in self.plates
        self.solids.add(obj)
        self.regions[obj] = (self.plates[obj][1][0][2], mm(field(params, "SweepVectorZ")))

    def CreateCylinder(self, params, attrs):
        assert field(attrs, "MaterialValue") == '"PM_FERRITE"'
        obj = field(attrs, "Name")
        self.solids.add(obj)
        self.poles[obj] = [mm(field(params, s)) for s in ("XCenter", "YCenter", "Radius")]
        self.regions[obj] = (mm(field(params, "ZCenter")), mm(field(params, "Height")))

    def Unite(self, selection, params):
        objs = field(selection, "Selections").split(",")
        assert len(objs) == 4 and not field(params, "KeepOriginals")
        for obj in objs[1:]:
            self.solids.remove(obj)

    def GetFaceIDs(self, obj):
        assert obj in self.solids
        return range(1, 9)

    def GetFaceByPosition(self, params):
        obj = field(params, "BodyName")
        probes = self.probes.setdefault(obj, [])
        probes.append(tuple(mm(field(params, a + "Position")) for a in "XYZ"))
        return len(probes)


class TestCore(unittest.TestCase):
    def test_profile(self):
        ed = Modeler()
        self.assertEqual(core.make_core(ed, lambda msg: None), ["CORE_BOT", "CORE_TOP"])
        self.assertEqual(ed.solids, set(["CORE_BOT", "CORE_TOP", "Foil_L01"]))
        v = 0.
        for tag,z,inner in (("BOT", -3.6, -1.6), ("TOP", 1.6, 0.)):
            plate = "CORE_" + tag
            pole = "POLE_" + tag
            self.assertEqual(ed.poles[pole], [0.,0.,4.])
            self.assertEqual(ed.regions[pole], (inner,1.6))
            self.assertEqual(ed.regions[plate], (z,2.))
            self.assertAlmostEqual(ed.plates[plate][0], 289.450619298, places=6)
            self.assertEqual(len(ed.probes[plate]), 8)
            v += 2*ed.plates[plate][0] + 1.6*math.pi*16.
            for suffix in ("_R","_L"):
                name = "LEG_" + tag + suffix
                self.assertEqual(ed.regions[name], (inner,1.6))
                self.assertAlmostEqual(ed.plates[name][0], 25.866665357, places=6)
                v += 1.6*ed.plates[name][0]
            left = ed.plates["LEG_"+tag+"_L"][1]
            right = ed.plates["LEG_"+tag+"_R"][1]
            self.assertEqual(left, [(-x,y,h) for x,y,h in right])
        self.assertAlmostEqual(v, 1484.19867934, places=6)
        self.assertRaises(RuntimeError, core.make_core, ed, lambda msg: None)

    def test_lost_probes(self):
        ed = Modeler()
        ed.GetFaceByPosition = lambda p: 0
        self.assertRaises(RuntimeError, core.make_core, ed, lambda msg: None)


if __name__ == "__main__":
    unittest.main()

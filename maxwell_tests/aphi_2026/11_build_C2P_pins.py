# -*- coding: utf-8 -*-
"""PM_FWX_01 C2P   |   Maxwell 3D AC Magnetic A-Phi   |   AEDT 2026 R1.4

Standalone test of individual pad terminals against 09_build_C2_caps.py.
This uses C2 geometry and operating conditions from Studio commit 306085a.
Run in a short writable folder via Tools > Run Script. A new project and
layout are created under runs. The script leaves existing projects intact.
Open Maxwell 3D > Boundary Display (Solver View) to inspect the initial mesh.
Compare with the original C2 in the +Z view with +X to the right.
V007 IN on +X is the source. V009 OUT on -X is the reference.
No field solve or export is needed.
"""
from __future__ import print_function
import io
import json
import math
import os
import re
import tempfile
import traceback
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
LABELS = {"C2P": "PM_C2P_Pins_OpenP1"}
FORMULATION = "AC Magnetic APhi"
FREQ = 500000
UNIT_BOX = (-1., -1., -1., 1., 1., 1.)


C2_MODEL = json.loads('{"contact_diameter_mm":1.955,"contact_layer":{"centers_mm":{"S1":{"in":[2.58195,10.74589],"out":[-2.58195,10.74589]}},"name":"PM_S1_Caps","thickness_mm":0.1,"z_mm":2.04},"contact_offset_mm":0.0,"cutouts":[[["arc",[4.175,0.0],[0.0,4.175],[-4.175,0.0]],["arc",[-4.175,0.0],[0.0,-4.175],[4.175,0.0]]],[["line",[-11.9,-5.95],[-11.9,5.95]],["arc",[-11.9,5.95],[-11.753553391,6.303553391],[-11.4,6.45]],["line",[-11.4,6.45],[-9.175,6.45]],["arc",[-9.175,6.45],[-8.821446609,6.303553391],[-8.675,5.95]],["line",[-8.675,5.95],[-8.675,4.612483062]],["arc",[-8.675,4.612483062],[-9.825,0.0],[-8.675,-4.612483062]],["line",[-8.675,-4.612483062],[-8.675,-5.95]],["arc",[-8.675,-5.95],[-8.821446609,-6.303553391],[-9.175,-6.45]],["line",[-9.175,-6.45],[-11.4,-6.45]],["arc",[-11.4,-6.45],[-11.753553391,-6.303553391],[-11.9,-5.95]]],[["line",[11.9,-5.95],[11.9,5.95]],["arc",[11.9,5.95],[11.753553391,6.303553391],[11.4,6.45]],["line",[11.4,6.45],[9.175,6.45]],["arc",[9.175,6.45],[8.821446609,6.303553391],[8.675,5.95]],["line",[8.675,5.95],[8.675,4.612483062]],["arc",[8.675,4.612483062],[9.825,0.0],[8.675,-4.612483062]],["line",[8.675,-4.612483062],[8.675,-5.95]],["arc",[8.675,-5.95],[8.821446609,-6.303553391],[9.175,-6.45]],["line",[9.175,-6.45],[11.4,-6.45]],["arc",[11.4,-6.45],[11.753553391,-6.303553391],[11.9,-5.95]]]],"drill_mm":0.5,"er":3.4,"foils":[{"contour":[["arc",[-5.119767438,-9.70881591],[-6.666698728,-10.210815495],[-7.168698312,-8.663884204]],["line",[-7.168698312,-8.663884204],[-6.748298642,-7.839552949]],["arc",[-6.748298642,-7.839552949],[-6.634306635,-7.154561256],[-6.935417129,-6.52882947]],["arc",[-6.935417129,-6.52882947],[4.327380218,8.48524634],[-1.212346998,-9.447530881]],["arc",[-1.212346998,-9.447530881],[-1.895654112,-9.571220757],[-2.383185039,-10.065711801]],["line",[-2.383185039,-10.065711801],[-2.80358471,-10.890043057]],["arc",[-2.80358471,-10.890043057],[-4.350516,-11.392042641],[-4.852515584,-9.84511135]],["line",[-4.852515584,-9.84511135],[-2.35272838,-4.943459737]],["arc",[-2.35272838,-4.943459737],[-1.808083808,-4.420807445],[-1.056706963,-4.348447469]],["arc",[-1.056706963,-4.348447469],[2.033073646,3.986506811],[-2.899359,-3.408715651]],["arc",[-2.899359,-3.408715651],[-2.516729696,-4.05940601],[-2.619980233,-4.807164297]],["line",[-2.619980233,-4.807164297],[-5.119767438,-9.70881591]]],"layer":"L02","winding":"P1"},{"contour":[["arc",[-2.709874121,-10.636244979],[-4.096717922,-11.48575323],[-4.946226174,-10.098909428]],["line",[-4.946226174,-10.098909428],[-4.730043923,-9.199174392]],["arc",[-4.730043923,-9.199174392],[-4.779237023,-8.506507202],[-5.218200938,-7.968437988]],["arc",[-5.218200938,-7.968437988],[2.225270052,9.261414481],[1.0283737,-9.469322707]],["arc",[1.0283737,-9.469322707],[0.3928727,-9.749226756],[0.034358278,-10.343932739]],["line",[0.034358278,-10.343932739],[-0.181823973,-11.243667775]],["arc",[-0.181823973,-11.243667775],[-1.568667775,-12.093176027],[-2.418176027,-10.706332225]],["line",[-2.418176027,-10.706332225],[-1.132709688,-5.356313449]],["arc",[-1.132709688,-5.356313449],[-0.725241275,-4.720882398],[-0.011562335,-4.474985063]],["arc",[-0.011562335,-4.474985063],[1.045468082,4.351163234],[-2.022766674,-3.991746483]],["arc",[-2.022766674,-3.991746483],[-1.498708895,-4.535038828],[-1.424407782,-5.286226203]],["line",[-1.424407782,-5.286226203],[-2.709874121,-10.636244979]]],"layer":"L04","winding":"P1"},{"contour":[["arc",[-0.15,-10.975],[-1.3,-12.125],[-2.45,-10.975]],["line",[-2.45,-10.975],[-2.45,-10.049657954]],["arc",[-2.45,-10.049657954],[-2.659655564,-9.387651654],[-3.212177986,-8.967025013]],["arc",[-3.212177986,-8.967025013],[0.0,9.525],[3.212177986,-8.967025013]],["arc",[3.212177986,-8.967025013],[2.659655564,-9.387651654],[2.45,-10.049657954]],["line",[2.45,-10.049657954],[2.45,-10.975]],["arc",[2.45,-10.975],[1.3,-12.125],[0.15,-10.975]],["line",[0.15,-10.975],[0.15,-5.472716419]],["arc",[0.15,-5.472716419],[0.397740491,-4.759675201],[1.034222222,-4.353849951]],["arc",[1.034222222,-4.353849951],[0.0,4.475],[-1.034222222,-4.353849951]],["arc",[-1.034222222,-4.353849951],[-0.397740491,-4.759675201],[-0.15,-5.472716419]],["line",[-0.15,-5.472716419],[-0.15,-10.975]]],"layer":"L06","winding":"P1"},{"contour":[["arc",[2.418176027,-10.706332225],[1.568667775,-12.093176027],[0.181823973,-11.243667775]],["line",[0.181823973,-11.243667775],[-0.034358278,-10.343932739]],["arc",[-0.034358278,-10.343932739],[-0.3928727,-9.749226756],[-1.0283737,-9.469322707]],["arc",[-1.0283737,-9.469322707],[-2.225270052,9.261414481],[5.218200938,-7.968437988]],["arc",[5.218200938,-7.968437988],[4.779237023,-8.506507202],[4.730043923,-9.199174392]],["line",[4.730043923,-9.199174392],[4.946226174,-10.098909428]],["arc",[4.946226174,-10.098909428],[4.096717922,-11.48575323],[2.709874121,-10.636244979]],["line",[2.709874121,-10.636244979],[1.424407782,-5.286226203]],["arc",[1.424407782,-5.286226203],[1.498708895,-4.535038828],[2.022766674,-3.991746483]],["arc",[2.022766674,-3.991746483],[-1.045468082,4.351163234],[0.011562335,-4.474985063]],["arc",[0.011562335,-4.474985063],[0.725241275,-4.720882398],[1.132709688,-5.356313449]],["line",[1.132709688,-5.356313449],[2.418176027,-10.706332225]]],"layer":"L08","winding":"P1"},{"contour":[["arc",[4.852515584,-9.84511135],[4.350516,-11.392042641],[2.80358471,-10.890043057]],["line",[2.80358471,-10.890043057],[2.383185039,-10.065711801]],["arc",[2.383185039,-10.065711801],[1.895654112,-9.571220757],[1.212346998,-9.447530881]],["arc",[1.212346998,-9.447530881],[-4.327380218,8.48524634],[6.935417129,-6.52882947]],["arc",[6.935417129,-6.52882947],[6.634306635,-7.154561256],[6.748298642,-7.839552949]],["line",[6.748298642,-7.839552949],[7.168698312,-8.663884204]],["arc",[7.168698312,-8.663884204],[6.666698728,-10.210815495],[5.119767438,-9.70881591]],["line",[5.119767438,-9.70881591],[2.619980233,-4.807164297]],["arc",[2.619980233,-4.807164297],[2.516729696,-4.05940601],[2.899359,-3.408715651]],["arc",[2.899359,-3.408715651],[-2.033073646,3.986506811],[1.056706963,-4.348447469]],["arc",[1.056706963,-4.348447469],[1.808083808,-4.420807445],[2.35272838,-4.943459737]],["line",[2.35272838,-4.943459737],[4.852515584,-9.84511135]]],"layer":"L10","winding":"P1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L01","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L03","winding":"S1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L05","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L07","winding":"S1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L09","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L11","winding":"S1"}],"land_diameter_mm":0.85,"layers":[{"name":"L01","signal":true,"thickness_mm":0.07,"z_mm":1.9700000000000002},{"name":"L02","signal":true,"thickness_mm":0.07,"z_mm":1.7730000000000001},{"name":"L03","signal":true,"thickness_mm":0.07,"z_mm":1.576},{"name":"L04","signal":true,"thickness_mm":0.07,"z_mm":1.379},{"name":"L05","signal":true,"thickness_mm":0.07,"z_mm":1.182},{"name":"L06","signal":true,"thickness_mm":0.07,"z_mm":0.9850000000000001},{"name":"L07","signal":true,"thickness_mm":0.07,"z_mm":0.788},{"name":"L08","signal":true,"thickness_mm":0.07,"z_mm":0.591},{"name":"L09","signal":true,"thickness_mm":0.07,"z_mm":0.394},{"name":"L10","signal":true,"thickness_mm":0.07,"z_mm":0.197},{"name":"L11","signal":true,"thickness_mm":0.07,"z_mm":0.0},{"name":"PM_Laminate","signal":false,"thickness_mm":2.04,"z_mm":0.0}],"outline":[["line",[-13.701724978,-13.701724978],[13.701724978,-13.701724978]],["line",[13.701724978,-13.701724978],[13.701724978,13.701724978]],["line",[13.701724978,13.701724978],[-13.701724978,13.701724978]],["line",[-13.701724978,13.701724978],[-13.701724978,-13.701724978]]],"plating_percent":14.000000000000002,"port_pins":{"S1":[1]},"sigma_S_m":44130128.1,"sites":[{"barrels":[[-6.731990029,-8.793232355],[-5.556475721,-9.57946776],[-5.751115173,-8.598592903],[-6.537350577,-9.774107211]],"kind":"out","winding":"P1"},{"barrels":[[-4.491384075,-10.122652522],[-3.164716219,-10.612501885],[-3.583125466,-9.704243275],[-4.072974828,-11.030911132]],"kind":"link","winding":"P1"},{"barrels":[[-2.002197796,-10.891823951],[-0.597802204,-11.058176049],[-1.216823951,-10.272802204],[-1.383176049,-11.677197796]],"kind":"link","winding":"P1"},{"barrels":[[0.597802204,-11.058176049],[2.002197796,-10.891823951],[1.216823951,-10.272802204],[1.383176049,-11.677197796]],"kind":"link","winding":"P1"},{"barrels":[[3.164716219,-10.612501885],[4.491384075,-10.122652522],[3.583125466,-9.704243275],[4.072974828,-11.030911132]],"kind":"link","winding":"P1"},{"barrels":[[5.556475721,-9.57946776],[6.731990029,-8.793232355],[5.751115173,-8.598592903],[6.537350577,-9.774107211]],"kind":"in","winding":"P1"},{"barrels":[[3.269488882,10.580693146],[1.894410881,10.911087591],[2.416752659,10.058351368],[2.747147104,11.433429369]],"kind":"in","winding":"S1"},{"barrels":[[0.707106781,11.051724978],[-0.707106781,11.051724978],[0.0,10.344618197],[0.0,11.75883176]],"kind":"link","winding":"S1"},{"barrels":[[-1.894410881,10.911087591],[-3.269488882,10.580693146],[-2.416752659,10.058351368],[-2.747147104,11.433429369]],"kind":"out","winding":"S1"}],"windings":[["P1","PM_W01"],["S1","PM_W02"]]}')


_CONTOURS = {'CORE': ('LALALALA', (('11.600000000', '-5.450000000'), ('11.600000000', '5.450000000'), ('11.365685425', '6.015685425'), ('10.800000000', '6.250000000'), ('-10.800000000', '6.250000000'), ('-11.365685425', '6.015685425'), ('-11.600000000', '5.450000000'), ('-11.600000000', '-5.450000000'), ('-11.365685425', '-6.015685425'), ('-10.800000000', '-6.250000000'), ('10.800000000', '-6.250000000'), ('11.365685425', '-6.015685425'), ('11.600000000', '-5.450000000'))), 'LEG_R': ('LALALALALA', (('11.600000000', '-5.450000000'), ('11.600000000', '5.450000000'), ('11.365685425', '6.015685425'), ('10.800000000', '6.250000000'), ('9.550000000', '6.250000000'), ('8.984314575', '6.015685425'), ('8.750000000', '5.450000000'), ('8.750000000', '5.044551516'), ('10.100000000', '0.000000000'), ('8.750000000', '-5.044551516'), ('8.750000000', '-5.450000000'), ('8.984314575', '-6.015685425'), ('9.550000000', '-6.250000000'), ('10.800000000', '-6.250000000'), ('11.365685425', '-6.015685425'), ('11.600000000', '-5.450000000'))), 'LEG_L': ('LALALALALA', (('-11.600000000', '-5.450000000'), ('-11.600000000', '5.450000000'), ('-11.365685425', '6.015685425'), ('-10.800000000', '6.250000000'), ('-9.550000000', '6.250000000'), ('-8.984314575', '6.015685425'), ('-8.750000000', '5.450000000'), ('-8.750000000', '5.044551516'), ('-10.100000000', '0.000000000'), ('-8.750000000', '-5.044551516'), ('-8.750000000', '-5.450000000'), ('-8.984314575', '-6.015685425'), ('-9.550000000', '-6.250000000'), ('-10.800000000', '-6.250000000'), ('-11.365685425', '-6.015685425'), ('-11.600000000', '-5.450000000')))}
_COLORS = {'CORE': '(110 110 125)'}
_MATERIALS = {'CORE': 'FERRITE_3C95_simple'}


def _pp_edb_object(obj, description):
    if obj is None or (hasattr(obj, "IsNull") and obj.IsNull()):
        raise RuntimeError("EDB could not create " + description)
    return obj


def _pp_edb_check(result, description):
    # Some EDB setters have a void return, others return a success flag.
    if result is not None and not result:
        raise RuntimeError("EDB rejected " + description)


def _pp_edb_contour(edb, segments):
    """Build true circular arcs. Check their midpoints, including the long horseshoe arcs."""
    from System.Collections.Generic import List
    geom = edb.Geometry
    val = edb.Utility.Value

    def point(xy):
        return geom.PointData(val(xy[0] * .001), val(xy[1] * .001))

    arcs = List[geom.ArcData]()
    for segment in segments:
        a, b = segment[1], segment[-1]
        start, end = point(a), point(b)
        if segment[0] == "line":
            arcs.Add(geom.ArcData(start, end))
            continue
        mid = segment[2]
        height_m = .001 * math.hypot(mid[0] - .5 * (a[0] + b[0]),
                                      mid[1] - .5 * (a[1] + b[1]))
        for h in (height_m, -height_m):
            arc = geom.ArcData(start, end, h)
            p = arc.GetMidPoint()
            error_m = math.hypot(p.X.ToDouble() - .001 * mid[0], p.Y.ToDouble() - .001 * mid[1])
            if error_m <= 1.e-9:
                arcs.Add(arc)
                break
        else:
            raise RuntimeError("EDB arc midpoint does not reproduce the Studio contour.")
    return _pp_edb_object(geom.PolygonData.CreateFromArcs(arcs, True), "closed contour")


def _pp_layer_handle(layer):
    # The collection owns its native layers. Newer EDB wrappers can otherwise
    # free a layer a second time when the managed wrapper is collected.
    from System.Reflection import BindingFlags
    prop = layer.GetType().GetProperty("IsOwner", BindingFlags.Instance | BindingFlags.NonPublic)
    if prop is not None and prop.CanWrite:
        prop.SetValue(layer, False, None)
    return layer


def _pp_stackup(spec):
    """Yield actual EDB strata, with optional contact metal above the PCB."""
    embedded = "core_slabs" in spec
    if "contact_layer" in spec:
        layer = spec["contact_layer"]
        yield layer, layer["name"], True, "PM_Pad_Cu"
    for item in spec["layers"]:
        signal = item["signal"]
        if signal or not embedded:
            yield item, item["name"], signal, "PM_Pad_Cu" if signal else "PM_Pad_Diel"
    if embedded:
        # The stack uses one laminate material throughout, including blank copper levels.
        bottom = min(item["z_mm"] for item in spec["layers"])
        top = max(item["z_mm"] + item["thickness_mm"] for item in spec["layers"])
        yield dict(z_mm=bottom, thickness_mm=top - bottom), "PM_Laminate", False, "PM_Pad_Diel"
    for slab in spec.get("core_slabs", []):
        yield slab, slab["name"], True, "PM_Pad_Ferrite"


def _pp_edb_layers(edb, layout, spec):
    cell, val = edb.Cell, edb.Utility.Value
    layers = cell.LayerCollection()
    _pp_edb_check(layers.SetMode(cell.LayerCollectionMode.Overlapping), "explicit stack elevations")
    embedded = "core_slabs" in spec
    for item, name, signal, material in _pp_stackup(spec):
        kind = cell.LayerType.SignalLayer if signal else cell.LayerType.DielectricLayer
        layer = cell.StackupLayer(name, kind, val(item["thickness_mm"] * .001),
                                  val(item["z_mm"] * .001), material)
        if signal:
            fill = "PM_Pad_Vacuum" if embedded or item is spec.get("contact_layer") else "PM_Pad_Diel"
            _pp_edb_check(layer.SetFillMaterial(fill), "fill for " + name)
        _pp_edb_check(layers.AddStackupLayerAtElevation(layer), "stack layer " + name)
        _pp_layer_handle(layer)
    outline_layer = cell.Layer("PM_Outline", cell.LayerType.OutlineLayer)
    _pp_edb_check(layers.AddLayerBottom(outline_layer), "outline layer")
    _pp_layer_handle(outline_layer)
    _pp_edb_check(layout.SetLayerCollection(layers), "ordered PCB stackup")
    actual = layout.GetLayerCollection()
    signals = []
    for item, name, signal, material in _pp_stackup(spec):
        layer = _pp_layer_handle(_pp_edb_object(cell.Layer.FindByName(actual, name), name))
        if material == "PM_Pad_Cu":
            signals.append(layer)
        if abs(float(layer.GetLowerElevation()) - .001 * item["z_mm"]) > 1.e-9:
            raise RuntimeError("Imported elevation differs for " + name)
        if embedded or "contact_layer" in spec:
            top = .001 * (item["z_mm"] + item["thickness_mm"])
            if not abs(float(layer.GetUpperElevation()) - top) <= 1.e-9 or layer.GetMaterial() != material:
                raise RuntimeError("Imported thickness or material differs for " + name)
    return signals


def _pp_edb_materials(edb, db, spec):
    import clr
    definition = edb.Definition
    properties = definition.MaterialPropertyId
    materials = [("PM_Pad_Cu", spec["sigma_S_m"], 1., 1.),
                 ("PM_Pad_Diel", 0., spec["er"], 1.)]
    if "core_slabs" in spec:
        mu_r = spec["core_mu_r"]
        if not spec["core_slabs"] or not (mu_r > 0. and mu_r < float("inf")):
            raise ValueError("Embedded ferrite requires core geometry and a positive finite permeability.")
        materials.append(("PM_Pad_Ferrite", 0., 1., mu_r))
    if "core_slabs" in spec or "contact_layer" in spec:
        materials.append(("PM_Pad_Vacuum", 0., 1., 1.))
    for name, sigma, er, mu in materials:
        material = _pp_edb_object(definition.MaterialDef.Create(db, name), name)
        for prop, magnitude in ((properties.Conductivity, sigma), (properties.Permittivity, er),
                                (properties.Permeability, mu), (properties.DielectricLossTangent, 0.),
                                (properties.MagneticLossTangent, 0.)):
            _pp_edb_check(material.SetProperty(prop, edb.Utility.Value(magnitude)), name + " material data")
            if name == "PM_Pad_Ferrite":
                # IronPython needs the out-double argument to distinguish EDB's overloads.
                stored = clr.StrongBox[float]()
                if not material.GetProperty(prop, stored):
                    raise RuntimeError("EDB could not read ferrite property " + str(prop))
                measured = stored.Value
                if math.isnan(measured) or abs(measured - magnitude) > 1.e-10 * max(1., abs(magnitude)):
                    raise RuntimeError("EDB ferrite %s: expected %.12g, read %.12g" %
                                       (prop, magnitude, measured))


def _pp_edb_padstack(edb, db, name, layers, diameter_mm, hole_mm=None, plating=None, limit_to_pads=False):
    from System import Array
    definition, val = edb.Definition, edb.Utility.Value
    zero = val(0.)
    data = definition.PadstackDefData.Create()
    _pp_edb_check(data.SetMaterial("PM_Pad_Cu"), name + " material")
    circle = definition.PadGeometryType.Circle
    if hole_mm is not None:
        hole = Array[val]([val(hole_mm * .001)])
        _pp_edb_check(data.SetHoleParameters(circle, hole, zero, zero, zero), name + " drill")
        ranges = definition.PadstackHoleRange
        hole_range = ranges.UpperPadToLowerPad if limit_to_pads else ranges.Through
        _pp_edb_check(data.SetHoleRange(hole_range), name + " hole range")
        _pp_edb_check(data.SetHolePlatingPercentage(val(plating)), name + " plating")
    size = Array[val]([val(diameter_mm * .001)])
    for layer in layers:
        _pp_edb_check(data.SetPadParameters(layer.GetName(), definition.PadType.RegularPad,
                                            circle, size, zero, zero, zero), name + " land")
    pad = _pp_edb_object(definition.PadstackDef.Create(db, name), name)
    _pp_edb_check(pad.SetData(data), name + " padstack definition")
    return pad


def _pp_check_range(instance, top, bottom, name):
    ok, first, last = instance.GetLayerRange()
    if not ok or set([first.GetName(), last.GetName()]) != set([top.GetName(), bottom.GetName()]):
        raise RuntimeError("Unexpected padstack layer range for " + name)


def _pp_edb_contacts(edb, db, layout, spec, signals, nets):
    """Keep drills within the PCB. Put each port pin on one copper layer."""
    val, cell = edb.Utility.Value, edb.Cell
    cap = spec.get("contact_layer")
    placement = signals[0]
    if cap is not None:
        if placement.GetName() != cap["name"] or len(signals) < 2:
            raise ValueError("Missing top contact metal or PCB copper layers.")
        # The hole-free regular pad itself forms a finite-thickness cap.
        # It must never become a land or drill layer of the PCB padstack.
        signals = signals[1:]
    top, bottom = signals[0], signals[-1]
    bounded = cap is not None or "core_slabs" in spec
    barrel_def = _pp_edb_padstack(edb, db, "PM_Through", signals, spec["land_diameter_mm"],
                                  spec["drill_mm"], spec["plating_percent"], bounded)
    contact_def = _pp_edb_padstack(edb, db, "PM_TopContact", [placement], spec["contact_diameter_mm"])
    ports = dict(spec["windings"])
    # An optional map selects one-based contact numbers on both electrodes.
    # Keep every net, foil and through pad, even on windings without a port.
    selected = spec.get("port_pins")
    if selected is not None and (not selected or not set(selected).issubset(ports)):
        raise ValueError("Expected port pins on known windings.")
    if cap is not None and (not selected or set(selected) != set(cap["centers_mm"]) or
                            any(tuple(numbers) != (1,) for numbers in selected.values())):
        raise ValueError("Each capped electrode requires exactly one centered pin.")
    pins = {}
    pad_instance = cell.Primitive.PadstackInstance
    cmp_def = _pp_edb_object(edb.Definition.ComponentDef.Create(db, "PM_TerminalLands", None),
                             "surface contact component definition")
    all_pins = []
    for site_no, site in enumerate(spec["sites"]):
        winding, kind = site["winding"], site["kind"]
        for index, (x, y) in enumerate(site["barrels"]):
            point = edb.Geometry.PointData(val(.001 * x), val(.001 * y))
            name = "V%03d_%02d" % (site_no + 1, index + 1)
            barrel = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, barrel_def, point, val(0.),
                                                       top, bottom, None, None), name)
            if bounded:
                _pp_check_range(barrel, top, bottom, name)
            if kind == "link":
                continue
            if selected is not None and index + 1 not in selected.get(winding, ()):
                continue
            if cap is None:
                x_contact, y_contact = x + spec["contact_offset_mm"], y
            else:
                # 01 labels the one cluster contact, independent of via 01.
                x_contact, y_contact = cap["centers_mm"][winding][kind]
            pt = edb.Geometry.PointData(val(.001 * x_contact), val(.001 * y_contact))
            name = "%s_%s_%02d" % (ports[winding], kind.upper(), index + 1)
            pin = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, contact_def, pt,
                                                     val(0.), placement, placement, None, None), name)
            if cap is not None:
                _pp_check_range(pin, placement, placement, name)
            _pp_edb_check(pin.SetIsLayoutPin(True), "surface pin " + name)
            _pp_edb_object(edb.Definition.ComponentDefPin.Create(cmp_def, name), "definition pin " + name)
            all_pins.append(pin)
            pins.setdefault((winding, kind), []).append(pin)
    component = _pp_edb_object(cell.Hierarchy.Component.Create(layout, "PM_Lands", cmp_def.GetName()),
                               "terminal lands")
    for pin in all_pins:
        _pp_edb_check(component.AddMember(pin), "terminal land " + pin.GetName())
    _pp_edb_check(component.SetComponentType(edb.Definition.ComponentType.Other), "terminal component type")
    _pp_edb_check(component.SetPlacementLayer(placement), "top-side port placement")

    bindings = [pair for pair in spec["windings"] if selected is None or pair[0] in selected]
    # Keep the contact copper and terminal roles from 09. The EDB
    # terminals now point to the individual hole-free pins themselves.
    if (cap is None or placement.GetName() != "PM_S1_Caps" or
            [tuple(pair) for pair in bindings] != [("S1", "PM_W02")] or
            len(all_pins) != 2 or len(pins) != 2):
        raise ValueError("Expected two S1 cap pins and one S1 circuit port.")
    terms = {}
    for kind, is_reference in (("in", False), ("out", True)):
        contacts = pins.get(("S1", kind), [])
        expected = "PM_W02_" + kind.upper() + "_01"
        if len(contacts) != 1 or contacts[0].GetName() != expected:
            raise RuntimeError("Expected one direct cap pin named " + expected)
        name = "PM_W02_Ref" if is_reference else "PM_W02"
        term = _pp_edb_object(cell.Terminal.PadstackInstanceTerminal.Create(
            layout, nets["S1"], name, contacts[0], placement, is_reference), name)
        _pp_edb_check(term.SetBoundaryType(cell.Terminal.BoundaryType.PortBoundary), name)
        _pp_edb_check(term.SetIsCircuitPort(True), name + " circuit port")
        terms[kind] = term
    _pp_edb_check(terms["in"].SetReferenceTerminal(terms["out"]), "PM_W02 reference")
    # Preserve the original layout metadata. Maxwell sets the drive separately.
    _pp_edb_check(terms["in"].SetImpedance(val(50.)), "PM_W02 reference impedance")
    for kind, term in terms.items():
        ok, pin, layer = term.GetParameters()
        if (not ok or pin.GetName() != pins[("S1", kind)][0].GetName() or
                layer.GetName() != placement.GetName()):
            raise RuntimeError("Direct S1 " + kind + " pin or layer readback failed.")
    return bindings


def build_pad_layout(desktop, directory, spec):
    """Return an on-disk single-cell EDB and only its assigned circuit ports."""
    import clr
    import sys
    from System import Tuple, Double, Boolean
    install = desktop.GetExeDir()
    if install not in sys.path:
        sys.path.append(install)
    clr.AddReference("Ansys.Ansoft.Edb")
    from Ansys.Ansoft import Edb as edb
    path = os.path.abspath(os.path.join(directory, "PM_Windings.aedb"))
    if os.path.exists(path):
        raise RuntimeError("The pad-port layout path already exists: " + path)
    db = _pp_edb_object(edb.Database.Create(path), "device layout " + path)
    try:
        cell = _pp_edb_object(edb.Cell.Cell.Create(db, edb.Cell.CellType.CircuitCell, "PM_Windings"),
                              "PCB design")
        layout = cell.GetLayout()
        _pp_edb_materials(edb, db, spec)
        signals = _pp_edb_layers(edb, layout, spec)
        nets = dict((w, _pp_edb_object(edb.Cell.Net.Create(layout, w), w)) for w, p in spec["windings"])
        profile = _pp_edb_contour(edb, spec["outline"])
        for cutout in spec["cutouts"]:
            profile.AddHole(_pp_edb_contour(edb, cutout))
        if len(list(profile.Holes)) != len(spec["cutouts"]):
            raise RuntimeError("The routed PCB profile is missing a cutout.")
        outline_net_name = "PM_Outline"
        while outline_net_name.lower() in [name.lower() for name in nets]:
            outline_net_name += "_"
        outline_net = _pp_edb_object(edb.Cell.Net.Create(layout, outline_net_name), "board outline net")
        outline = _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, "PM_Outline", outline_net, profile),
                                 "routed board outline")
        extent = cell.GetHFSSExtentInfo()
        extent.DielectricExtentType = edb.Utility.HFSSExtentInfoType.Polygon
        extent.DielectricBasePolygon = outline
        extent.DielectricExtentSize = Tuple[Double, Boolean](0., False)
        _pp_edb_check(cell.SetHFSSExtentInfo(extent), "PCB dielectric extent")
        for foil in spec["foils"]:
            _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, foil["layer"], nets[foil["winding"]],
                                                            _pp_edb_contour(edb, foil["contour"])),
                           foil["layer"] + " " + foil["winding"] + " copper")
        bindings = _pp_edb_contacts(edb, db, layout, spec, signals, nets)
        _pp_edb_check(db.Save(), "finished pad-port database")
    finally:
        db.Close()
    if not os.path.isfile(os.path.join(path, "edb.def")):
        raise RuntimeError("Missing edb.def after saving " + path)
    return path, bindings


def _pad_insert_component(project, editor, edb_path):
    """Reference a single-design EDB at its board-global origin, in millimetres."""
    manager = project.GetDefinitionManager().GetManager("Component")
    requested = "PM_LayoutDefinition"
    definition = manager.Add(["NAME:" + requested, "Info:=", [], "CircuitEnv:=", 0,
        "Refbase:=", "U", "NumParts:=", 1, "ModSinceLib:=", True,
        "Terminal:=", [], "CompExtID:=", 9, "ModelEDBFilePath:=", edb_path,
        "EDBCompPassword:=", ""])
    # Some AEDT automation bindings expose this creation call as void.
    defined = list(manager.GetNames())
    if definition not in defined:
        if requested not in defined:
            raise RuntimeError("AEDT did not register the layout component from " + edb_path)
        definition = requested
    editor.InsertNativeComponent(["NAME:InsertNativeComponentData",
        "TargetCS:=", "Global", "SubmodelDefinitionName:=", "PM_PCB",
        ["NAME:ComponentPriorityLists"], "NextUniqueID:=", 0,
        "MoveBackwards:=", False, "DatasetType:=", "ComponentDatasetType",
        ["NAME:DatasetDefinitions"], ["NAME:BasicComponentInfo", "ComponentName:=", "PM_PCB",
        "Company:=", "", "Company URL:=", "", "Model Number:=", "", "Help URL:=", "",
        "Version:=", "1.0", "Notes:=", "", "IconType:=", "Layout Component"],
        ["NAME:GeometryDefinitionParameters", ["NAME:VariableOrders"]],
        ["NAME:DesignDefinitionParameters", ["NAME:VariableOrders"]],
        ["NAME:MaterialDefinitionParameters", ["NAME:VariableOrders"]],
        "DefReferenceCSID:=", 1, "MapInstanceParameters:=", "DesignVariable",
        "UniqueDefinitionIdentifier:=", "", "OriginFilePath:=", "", "IsLocal:=", False,
        "ChecksumString:=", "", "ChecksumHistory:=", [], "VersionHistory:=", [],
        ["NAME:NativeComponentDefinitionProvider", "Type:=", "Layout Component",
         "Unit:=", "mm", "EDBDefinition:=", definition, ["NAME:VariableMap"],
         "ReferenceCS:=", "Global", "CSToImport:=", ["Global"]],
        ["NAME:InstanceParameters", "GeometryParameters:=", "", "MaterialParameters:=", "",
         "DesignParameters:=", ""]])


def _pad_proxy_names(design, bindings):
    """Map the imported layout definitions to actual Maxwell excitation names."""
    excitations = design.GetChildObject("Excitations")
    nodes = {}
    for name in excitations.GetChildNames():
        node = excitations.GetChildObject(name)
        props = list(node.GetPropNames())
        if "Definition Port Name" in props:
            original = str(node.GetPropValue("Definition Port Name"))
            if original in nodes:
                raise RuntimeError("Two Maxwell proxy ports reference the same layout port " + original)
            nodes[original] = str(name)
    if set(nodes) != set(port for winding, port in bindings):
        raise RuntimeError("Layout port definitions and imported Maxwell proxy ports differ. "
                           "Expected %s; found %s." % (list(bindings), sorted(nodes)))
    return dict((winding, nodes[port]) for winding, port in bindings)


def _pad_set_choice(node, prop, value):
    if str(node.GetPropValue(prop)).strip().lower() != value.lower():
        node.SetPropValue(prop, value)
    if str(node.GetPropValue(prop)).strip().lower() != value.lower():
        raise RuntimeError("Could not set proxy property %s to %s" % (prop, value))


def _pad_read_si(text, unit):
    """Read an AEDT literal from an excitation with explicit or implicit SI unit."""
    match = re.match(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([A-Za-z]*)\s*$",
                     str(text))
    if not match:
        raise ValueError("Unexpected proxy excitation value: %s" % text)
    factor = {"": 1., unit: 1., "m" + unit: .001, "u" + unit: 1.e-6, "k" + unit: 1000.}
    if match.group(2) not in factor:
        raise ValueError("Unexpected proxy excitation unit: %s" % text)
    return float(match.group(1)) * factor[match.group(2)]


def _pad_set_drives(design, ports, drive_modes):
    if set(drive_modes) != set(ports):
        raise ValueError("Each winding needs an explicit current or voltage drive")
    excitations = design.GetChildObject("Excitations")
    for winding, port in ports.items():
        mode, value = drive_modes[winding]
        if mode not in ("Current", "Voltage"):
            raise ValueError("Expected a current or differential-voltage excitation")
        node = excitations.GetChildObject(port)
        _pad_set_choice(node, "Excitation Type", mode)
        # Refresh the dynamic property list after changing from voltage to current.
        node = excitations.GetChildObject(port)
        unit = "A" if mode == "Current" else "V"
        node.SetPropValue(mode, "%.12g%s" % (value, unit))
        reading = _pad_read_si(node.GetPropValue(mode), unit)
        if abs(reading - value) > 1.e-10 * max(1., abs(value)):
            raise RuntimeError("AEDT read back the wrong %s for %s" % (mode, port))
        _pad_set_choice(node, "Negative Terminal", "Floating" if mode == "Voltage" else "Ideal Ground")
        phases = [prop for prop in node.GetPropNames() if str(prop).strip().lower() in
                  ("phase", "current phase", "voltage phase", "phase angle")]
        for prop in phases:
            node.SetPropValue(prop, "0deg")
            phase = _pad_read_si(node.GetPropValue(prop), "deg")
            if abs(phase) > 1.e-9:
                raise RuntimeError("Expected zero excitation phase for " + port)


def _attributes(name, group):
    bore = name.endswith("_H")
    material = "vacuum" if bore else _MATERIALS[group]
    return ["NAME:Attributes", "Name:=", name, "Flags:=", "", "Color:=", _COLORS[group],
            "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "",
            "MaterialValue:=", '"' + material + '"', "SurfaceMaterialValue:=", '""',
            "SolveInside:=", not bore, "ShellElement:=", False, "ShellElementThickness:=", "0mm",
            "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False]


def _sweep(editor, name, group, tag, z, height):
    kinds, contour = _CONTOURS[tag]
    points = ["NAME:PolylinePoints"]
    for x, y in contour:
        points.append(["NAME:PLPoint", "X:=", x+"mm", "Y:=", y+"mm", "Z:=", z])
    segments = ["NAME:PolylineSegments"]
    start = 0
    for kind in kinds:
        if kind == "A":
            segments.append(["NAME:PLSegment", "SegmentType:=", "Arc", "StartIndex:=", start,
                             "NoOfPoints:=", 3, "NoOfSegments:=", "0"])
            start += 2
        else:
            segments.append(["NAME:PLSegment", "SegmentType:=", "Line", "StartIndex:=", start,
                             "NoOfPoints:=", 2])
            start += 1
    editor.CreatePolyline(
        ["NAME:PolylineParameters", "IsPolylineCovered:=", True, "IsPolylineClosed:=", True,
         points, segments, ["NAME:PolylineXSection", "XSectionType:=", "None", "XSectionOrient:=", "Auto",
         "XSectionWidth:=", "0mm", "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
         "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"]],
        _attributes(name, group))
    editor.SweepAlongVector(
        ["NAME:Selections", "Selections:=", name, "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round",
         "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm",
         "SweepVectorZ:=", height])


def _cylinder(editor, name, group, x, y, z, radius, height):
    editor.CreateCylinder(
        ["NAME:CylinderParameters", "XCenter:=", x, "YCenter:=", y, "ZCenter:=", z,
         "Radius:=", radius, "Height:=", height, "WhichAxis:=", "Z", "NumSides:=", "0"],
        _attributes(name, group))


def _unite(editor, parts):
    editor.Unite(["NAME:Selections", "Selections:=", ",".join(parts)],
                 ["NAME:UniteParameters", "KeepOriginals:=", False])


def _ferrite(oProject):
    oDefinitionManager = oProject.GetDefinitionManager()
    oDefinitionManager.AddMaterial(["NAME:FERRITE_3C95_simple", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,
        ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
        "permittivity:=", "1", "permeability:=", "3000", "conductivity:=", "0.2", "mass_density:=", "4800", "saturation_mag:=", "0.41Tesla"])
    # --- Power Ferrite core loss from the JSON material ---
    # Ferroxcube Steinmetz coefficients workbook, 300-400 kHz band  *** EXTRAPOLATED: 500 kHz is outside the tabulated range ***
    # *** WARNING: 500 kHz / 100 C is outside the material's tabulated range - extrapolated. ***
    # Pv[W/m3] = cm*f[Hz]^x*B[T]^y ; cm=0.00078696 x=2.0550 y=2.5350, mass_density=4800 kg/m3
    oDefinitionManager = oProject.GetDefinitionManager()
    oDefinitionManager.EditMaterial("FERRITE_3C95_simple", ["NAME:FERRITE_3C95_simple", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,
        ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
        "permittivity:=", "1", "permeability:=", "3000", "conductivity:=", "0.2",
        ["NAME:core_loss_type", "property_type:=", "ChoiceProperty", "Choice:=", "Power Ferrite"],
        "core_loss_cm:=", "0.00078696", "core_loss_x:=", "2.055000", "core_loss_y:=", "2.535000", "core_loss_kdc:=", "0", "mass_density:=", "4800kg_per_m3", "core_loss_equiv_cut_depth:=", "0.001meter"])


def _core(editor):
    for side, yoke_z, pole_z in (("BOT", "-2.580000mm", "-0.580000mm"),
                                 ("TOP", "2.620000mm", "1.020000mm")):
        _sweep(editor, "CORE_"+side, "CORE", "CORE", yoke_z, "2.000000mm")
        _cylinder(editor, "POLE_"+side, "CORE", "0mm", "0mm", pole_z, "4.000000mm", "1.600000mm")
        for end in ("R", "L"):
            _sweep(editor, "LEG_"+side+"_"+end, "CORE", "LEG_"+end, pole_z, "1.600000mm")
        _unite(editor, ["CORE_"+side, "POLE_"+side, "LEG_"+side+"_R", "LEG_"+side+"_L"])


def _region(oEditor):
    oEditor.CreateRegion(["NAME:RegionParameters", "+XPaddingType:=", "Absolute Position", "+XPadding:=", "41.105175mm", "-XPaddingType:=", "Absolute Position", "-XPadding:=", "-41.105175mm", "+YPaddingType:=", "Absolute Position", "+YPadding:=", "41.105175mm", "-YPaddingType:=", "Absolute Position", "-YPadding:=", "-41.105175mm", "+ZPaddingType:=", "Absolute Position", "+ZPadding:=", "11.820000mm", "-ZPaddingType:=", "Absolute Position", "-ZPadding:=", "-9.780000mm"],
        ["NAME:Attributes", "Name:=", "Region", "Flags:=", "Wireframe#", "Color:=", "(255 255 255)", "Transparency:=", 1, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"vacuum\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])


def check_faces(boundary, name, faces, log):
    """AEDT 2026 returns the face IDs as strings on some installations."""
    try:
        actual = [int(i) for i in boundary.GetAssignment(name)]
    except Exception as exc:
        log("CHECK %s on faces %s in Boundary Display. Readback unavailable: %s" %
            (name, faces, exc))
        return
    if sorted(actual) != sorted(faces):
        raise RuntimeError("%s faces %s differ from expected %s." % (name, actual, faces))


def outer_flux(design, editor, log, lead_faces=()):
    """Match the R2 flux condition using only the six vacuum Region faces."""
    faces = [int(fid) for fid in (editor.GetFaceIDs("Region") or [])]
    if (len(faces) != 6 or len(set(faces)) != 6 or min(faces) <= 0 or
            set(faces).intersection(lead_faces)):
        raise ValueError("Expected six distinct exterior Region faces clear of terminal IDs: %s" % faces)
    boundary = design.GetModule("BoundarySetup")
    boundary.AssignFluxTangential(["NAME:PM_OuterFlux", "Faces:=", faces])
    log("PM_OuterFlux: Flux Tangential assigned to Region faces %s." % faces)
    check_faces(boundary, "PM_OuterFlux", faces, log)


def core_and_region(oProject, oEditor):
    """Case C. The layout component already supplies all PCB materials and geometry."""
    _ferrite(oProject)
    _core(oEditor)
    _region(oEditor)


def aphi(d):
    if not d or d.GetDesignType() != "Maxwell 3D":
        return False
    text = (u"%s" % d.GetSolutionType()).lower().replace(u"\u03c6", "phi").replace(u"\u03d5", "phi")
    return re.sub("[^a-z]", "", text) in ("acmagneticaphi", "acmagneticaphiformulation",
                                         "eddycurrentaphi", "eddycurrentaphiformulation")


def blank(d):
    ed = d.SetActiveEditor("3D Modeler")
    return (not any(list(ed.GetObjectsInGroup(g) or []) for g in ("Solids", "Sheets", "Lines"))
            and not list(d.GetModule("BoundarySetup").GetExcitations() or [])
            and not list(d.GetModule("AnalysisSetup").GetSetups() or []))


def new_design(desktop, label, log):
    # A known-empty template can bypass release-specific solution type aliases.
    source = None
    try:
        old = desktop.GetActiveProject()
        active = old.GetActiveDesign() if old else None
        if aphi(active) and blank(active):
            source = old, active.GetName().split(";")[-1]
    except Exception as exc:
        log("No usable blank template. " + str(exc))
    if source:
        source[0].CopyDesign(source[1])
    project = desktop.NewProject()
    if source:
        project.Paste()
        names = [s.split(";")[-1] for s in (project.GetTopDesignList() or [])]
        if len(names) != 1:
            raise RuntimeError("Expected exactly one copied blank design in the new project.")
        d = project.SetActiveDesign(names[0])
        if names[0] != label:
            d.RenameDesignInstance(names[0], label)
    else:
        try:
            project.InsertDesign("Maxwell 3D", label, "AC Magnetic", "")
            project.SetActiveDesign(label).SetSolutionType(FORMULATION)
        except Exception as exc:
            raise RuntimeError("Design creation failed. Activate a blank AC Magnetic A-Phi design and retry. "
                               + str(exc))
    d = project.SetActiveDesign(label)
    if not aphi(d) or not blank(d):
        raise RuntimeError("Could not verify an empty Maxwell 3D AC Magnetic A-Phi design. "
                           "Activate a blank A-Phi design and retry.")
    log(u"Native formulation = %s" % d.GetSolutionType())
    d.SetActiveEditor("3D Modeler").SetModelUnits(
        ["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    # 2026.1.4 rejected the documented threshold setter even with the
    # intended values. Preserve the design settings and check in the UI.
    log("CHECK Design Settings > Material Thresholds before solving. Verify perfect conductor "
        ">= 1e30 S/m and insulator < 1 S/m. Script left both settings unchanged.")
    return project, d


def check(d, case, log):
    if not aphi(d) or d.GetName().split(";")[-1] != LABELS[case]:
        raise ValueError("Activate the unmodified "+LABELS[case]+" AC Magnetic A-Phi design.")
    ed = d.SetActiveEditor("3D Modeler")
    if ed.GetActiveCoordinateSystem() != "Global" or str(ed.GetModelUnits()).lower() != "mm":
        raise ValueError("Use Global coordinates and mm.")
    if "Setup1" not in list(d.GetModule("AnalysisSetup").GetSetups() or []):
        raise ValueError("Missing Setup1.")
    try:
        setup = d.GetChildObject("Analysis").GetChildObject("Setup1")
        if "Frequency" not in list(setup.GetPropNames() or []):
            raise ValueError("Frequency not exposed.")
        hz = float(setup.GetPropSIValue("Frequency"))
        if math.isnan(hz):
            raise ValueError("Frequency not available.")
    except Exception:
        log("CHECK Verify Setup1 is 500 kHz. Frequency readback unavailable.")
    else:
        if not abs(hz-FREQ) < 0.01:
            raise ValueError("Expected 500 kHz. Found %s Hz." % hz)
    solids = set(ed.GetObjectsInGroup("Solids") or [])
    known = set(("CORE_TOP", "CORE_BOT", "Region"))
    if case == "B":
        known.update(("P1", "S1", "PCB"))
    if ((case == "B" and solids != known) or not known.issubset(solids)
            or (case != "B" and solids.intersection(("P1", "S1", "PCB")))):
        raise ValueError("Unexpected geometry. Verify the active project and the supplied fixture.")
    boundary = d.GetModule("BoundarySetup")
    missing = []
    for name in sorted(known):
        try:
            state = str(boundary.GetDisplacementCurrent(name)).strip().lower()
        except Exception:
            state = ""
        if state in ("true", "1", "-1"):
            raise ValueError("Displacement current reads ON for "+name+". This comparison requires OFF.")
        if state not in ("false", "0"):
            missing.append(name)
    if missing:
        log("CHECK Verify global displacement OFF. No readback on "+", ".join(missing))
    else:
        log("Displacement reads OFF on "+", ".join(sorted(known)))
    return ed


def check_screen_limit(design, log):
    """Check the requested cap on a new build when AEDT exposes the property."""
    try:
        setup = design.GetChildObject("Analysis").GetChildObject("Setup1")
        prop = next(p for p in setup.GetPropNames()
                    if re.sub("[^a-z]", "", str(p).lower()) in
                    ("maximumpasses", "maximumnumberofpasses", "maxpasses"))
        limit = float(setup.GetPropValue(prop))
        if not 0 < limit < float("inf"):
            raise ValueError("Invalid pass limit readback.")
    except Exception:
        log("CHECK Maximum pass count not readable. Verify Setup1 has at most 7 passes before Analyze.")
        return
    if limit > 7:
        raise ValueError("Setup1 allows %g passes. Expected at most 7. Stop before Analyze." % limit)
    log("Setup1 maximum pass count read back as %g." % limit)


def configure(d, log):
    screen = True
    # Eddy currents are automatic in AC A-Phi. Displacement is a domain flag.
    d.GetModule("BoundarySetup").SetEddyEffect(
        ["NAME:Eddy Effect Setting", ["NAME:EddyEffectVector", "Displacement Current:=", False]])
    d.GetModule("AnalysisSetup").InsertSetup(FORMULATION, [
        "NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
        "MaximumPasses:=", 7 if screen else 15, "MinimumPasses:=", 4 if screen else 5,
        "MinimumConvergedPasses:=", 1 if screen else 2,
        "PercentRefinement:=", 20 if screen else 30, "SolveFieldOnly:=", screen,
        "PercentError:=", 1.0 if screen else 0.5,
        "SolveMatrixAtLast:=", not screen, "UseNonLinearIterNum:=", False,
        "NonLinearResidual:=", 0.0001, "Frequency:=", "%dHz" % FREQ,
        "HasSweepSetup:=", False, "SaveAllFields:=", True])
    if screen:
        log("Contact screening only. Setup1 requests fields only, 4-7 passes, 20% refinement, "
            "1% energy target and one converged pass. No RL or GC extraction.")
        return True


def _check_position(editor, log, top=2.04):
    # Only call after the EDB and its proxy ports have been checked, and
    # before adding any native geometry. The envelope includes proxy geometry.
    expected = "L11 bottom z=0 mm, L01 top z=2.04 mm"
    if top > 2.04:
        expected += " and S1 cap tops z=%.3f mm" % top
    try:
        box = [float(x) for x in editor.GetModelBoundingBox()]
        if len(box) != 6 or not all(abs(x) < 1.e6 for x in box) or box[5] <= box[2]:
            raise ValueError("missing layout extent")
    except Exception as exc:
        log("CHECK layout bounds manually. Global XY centered, %s. Bounding box unavailable (%s)." %
            (expected, exc))
        return
    log("Layout-only bounding box (mm): %s" % box)
    if tuple(box) == UNIT_BOX:
        # 2026.1.4 can return this cube for a layout-only design. It gives
        # no usable foil elevations. Never move or rescale the PCB from it.
        log("CHECK Maxwell returned [-1,-1,-1,1,1,1] mm. PCB placement unverified. "
            "Use Show Layout before solving. Verify Global origin, %s. "
            "Stop if the actual conductors are missing or offset." % expected)
        return
    half = 13.701725
    if abs(box[2]) > .01 or abs(box[5] - top) > .01:
        raise ValueError("Unexpected layout z bounds %.9g to %.9g mm, expected 0 to %.9g mm. "
                         "Check Global placement and units before solving C." % (box[2], box[5], top))
    if any(abs(box[i]-target) > .01 for i, target in ((0, -half), (1, -half), (3, half), (4, half))):
        # A virtual component may expose copper instead of laminate bounds.
        log("CHECK Confirm the PCB outline spans +/-13.701725 mm on X and Y, "
            "centered at Global (0,0). See layout bounds in run_log.txt.")


def build_direct_pins(desktop, directory, log):
    label = LABELS["C2P"]
    spec = C2_MODEL
    if str(desktop.GetVersion()).split(".")[0].isdigit() and int(str(desktop.GetVersion()).split(".")[0]) < 2026:
        raise ValueError("Use AEDT 2026 R1 or later.")
    log("Standalone C2P. AEDT " + str(desktop.GetVersion()))
    project, design = new_design(desktop, label, log)
    path = os.path.join(directory, "FWX_C2P_" + uuid.uuid4().hex[:8] + ".aedt")
    project.SaveAs(path, False)
    log("New project " + path)
    editor = design.SetActiveEditor("3D Modeler")
    if editor.GetModelUnits() != "mm" or editor.GetActiveCoordinateSystem() != "Global":
        raise ValueError("C2P requires Global coordinates in mm.")
    layout, bindings = build_pad_layout(desktop, directory, spec)
    if [tuple(pair) for pair in bindings] != [("S1", "PM_W02")]:
        raise ValueError("Expected the S1 port only.")
    log("EDB " + layout)
    log("Both direct pad terminals read back on PM_S1_Caps. No pin groups created.")
    log("C2 copper geometry unchanged. P1 open, 36 barrels, V008 uncovered.")
    log("Two 1.955 mm diameter copper pads on PM_S1_Caps. Bottom z=2.040 mm, top z=2.140 mm.")
    _pad_insert_component(project, editor, layout)
    ports = _pad_proxy_names(design, bindings)
    log("Imported S1 proxy = " + ports["S1"])
    if set(design.GetChildObject("Excitations").GetChildNames()) != set(ports.values()):
        raise RuntimeError("Only one S1 proxy excitation may be present.")
    _check_position(editor, log, 2.140)
    core_and_region(project, editor)
    outer_flux(design, editor, log)
    _pad_set_drives(design, ports, {"S1": ("Current", 1.)})
    configure(design, log)
    project.Save()
    check(design, "C2P", log)
    check_screen_limit(design, log)
    if _pad_proxy_names(design, bindings) != ports:
        raise RuntimeError("Unexpected proxy after setup.")
    node = design.GetChildObject("Excitations").GetChildObject(ports["S1"])
    if (str(node.GetPropValue("Excitation Type")).strip().lower() != "current" or
            str(node.GetPropValue("Negative Terminal")).strip().lower() != "ideal ground" or
            not abs(_pad_read_si(node.GetPropValue("Current"), "A") - 1.) < 1.e-9):
        raise ValueError("Expected 1 A peak and Ideal Ground.")
    if "Direction Swapped" in list(node.GetPropNames() or []):
        swapped = str(node.GetPropValue("Direction Swapped")).strip().lower()
        if swapped in ("1", "-1", "true", "yes", "checked"):
            raise RuntimeError("Unexpected S1 direction swap. Check the port before comparing.")
    if int(design.ValidateDesign()) != 1:
        raise RuntimeError("Design validation failed. Check Message Manager.")
    log("C2P matches 09. IN source V007 at +2.581950 mm. OUT reference V009 at -2.581950 mm.")
    log("C2P ready. Open Boundary Display (Solver View). Show both individual S1 terminals from +Z, "
        "with +X to the right. Compare both footprints with 09 (C2). No Analyze or export needed.")


def run(desktop):
    root = os.path.join(HERE, "runs")
    if not os.path.isdir(root):
        os.makedirs(root)
    directory = tempfile.mkdtemp(prefix="C2P_", dir=root)
    path = os.path.join(directory, "run_log.txt")

    def log(msg):
        with io.open(path, "a", encoding="utf-8") as out:
            out.write(u"%s\n" % msg)
        if msg.startswith(("CHECK", "C2P ")):
            desktop.AddMessage("", "", 1 if msg.startswith("CHECK") else 0, msg)

    desktop.AddMessage("", "", 0, "C2P diagnostic in " + directory)
    try:
        build_direct_pins(desktop, directory, log)
    except Exception:
        log(traceback.format_exc())
        desktop.AddMessage("", "", 2, "C2P incomplete. See " + path)
        raise
    return directory


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run(oDesktop)

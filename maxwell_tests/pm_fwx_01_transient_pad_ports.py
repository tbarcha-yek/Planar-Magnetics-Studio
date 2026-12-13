# -*- coding: utf-8 -*-
# Planar Magnetics Studio 7.18.1 | jumper-free pad-port comparison
# Transient A-Phi. AEDT Tools > Run Script, 2024 R2 or newer.
# Requires Maxwell 3D and HFSS 3D Layout. Start with an empty session or an open project.
# Samples per period, initial and maximum settling periods, relative repeat tolerance,
# and a second solve at half the timestep to check numerical convergence.
TRANSIENT_SETTINGS = dict(steps_per_cycle=64, cycles=8, max_cycles=32, repeat_tolerance=0.005, refine=True)
# Each case builds its own Maxwell project in the output folder. Copper is the only dissipative material.
# Set True to compare with the barrel-and-foil copper in the original jumper model.
MATCH_JUMPER_BARRELS = True
LEGACY_BARREL_CONTACTS = {'contact_diameter_mm': 0.028000000000000004, 'contact_offset_mm': 0.23249999999999998, 'land_diameter_mm': 0.5}
import json
PAD_MODEL = json.loads('{"copper_sigma_S_m":44130128.09740543,"frequency_hz":500000.0,"layout":{"contact_diameter_mm":0.13999999999999999,"contact_offset_mm":0.3375,"cutouts":[[["arc",[4.175,0.0],[0.0,4.175],[-4.175,0.0]],["arc",[-4.175,0.0],[0.0,-4.175],[4.175,0.0]]],[["line",[-11.9,-5.95],[-11.9,5.95]],["arc",[-11.9,5.95],[-11.753553391,6.303553391],[-11.4,6.45]],["line",[-11.4,6.45],[-9.175,6.45]],["arc",[-9.175,6.45],[-8.821446609,6.303553391],[-8.675,5.95]],["line",[-8.675,5.95],[-8.675,4.612483062]],["arc",[-8.675,4.612483062],[-9.825,0.0],[-8.675,-4.612483062]],["line",[-8.675,-4.612483062],[-8.675,-5.95]],["arc",[-8.675,-5.95],[-8.821446609,-6.303553391],[-9.175,-6.45]],["line",[-9.175,-6.45],[-11.4,-6.45]],["arc",[-11.4,-6.45],[-11.753553391,-6.303553391],[-11.9,-5.95]]],[["line",[11.9,-5.95],[11.9,5.95]],["arc",[11.9,5.95],[11.753553391,6.303553391],[11.4,6.45]],["line",[11.4,6.45],[9.175,6.45]],["arc",[9.175,6.45],[8.821446609,6.303553391],[8.675,5.95]],["line",[8.675,5.95],[8.675,4.612483062]],["arc",[8.675,4.612483062],[9.825,0.0],[8.675,-4.612483062]],["line",[8.675,-4.612483062],[8.675,-5.95]],["arc",[8.675,-5.95],[8.821446609,-6.303553391],[9.175,-6.45]],["line",[9.175,-6.45],[11.4,-6.45]],["arc",[11.4,-6.45],[11.753553391,-6.303553391],[11.9,-5.95]]]],"drill_mm":0.5,"er":3.4,"foils":[{"contour":[["arc",[-5.119767438,-9.70881591],[-6.666698728,-10.210815495],[-7.168698312,-8.663884204]],["line",[-7.168698312,-8.663884204],[-6.748298642,-7.839552949]],["arc",[-6.748298642,-7.839552949],[-6.634306635,-7.154561256],[-6.935417129,-6.52882947]],["arc",[-6.935417129,-6.52882947],[4.327380218,8.48524634],[-1.212346998,-9.447530881]],["arc",[-1.212346998,-9.447530881],[-1.895654112,-9.571220757],[-2.383185039,-10.065711801]],["line",[-2.383185039,-10.065711801],[-2.80358471,-10.890043057]],["arc",[-2.80358471,-10.890043057],[-4.350516,-11.392042641],[-4.852515584,-9.84511135]],["line",[-4.852515584,-9.84511135],[-2.35272838,-4.943459737]],["arc",[-2.35272838,-4.943459737],[-1.808083808,-4.420807445],[-1.056706963,-4.348447469]],["arc",[-1.056706963,-4.348447469],[2.033073646,3.986506811],[-2.899359,-3.408715651]],["arc",[-2.899359,-3.408715651],[-2.516729696,-4.05940601],[-2.619980233,-4.807164297]],["line",[-2.619980233,-4.807164297],[-5.119767438,-9.70881591]]],"layer":"L02","winding":"P1"},{"contour":[["arc",[-2.709874121,-10.636244979],[-4.096717922,-11.48575323],[-4.946226174,-10.098909428]],["line",[-4.946226174,-10.098909428],[-4.730043923,-9.199174392]],["arc",[-4.730043923,-9.199174392],[-4.779237023,-8.506507202],[-5.218200938,-7.968437988]],["arc",[-5.218200938,-7.968437988],[2.225270052,9.261414481],[1.0283737,-9.469322707]],["arc",[1.0283737,-9.469322707],[0.3928727,-9.749226756],[0.034358278,-10.343932739]],["line",[0.034358278,-10.343932739],[-0.181823973,-11.243667775]],["arc",[-0.181823973,-11.243667775],[-1.568667775,-12.093176027],[-2.418176027,-10.706332225]],["line",[-2.418176027,-10.706332225],[-1.132709688,-5.356313449]],["arc",[-1.132709688,-5.356313449],[-0.725241275,-4.720882398],[-0.011562335,-4.474985063]],["arc",[-0.011562335,-4.474985063],[1.045468082,4.351163234],[-2.022766674,-3.991746483]],["arc",[-2.022766674,-3.991746483],[-1.498708895,-4.535038828],[-1.424407782,-5.286226203]],["line",[-1.424407782,-5.286226203],[-2.709874121,-10.636244979]]],"layer":"L04","winding":"P1"},{"contour":[["arc",[-0.15,-10.975],[-1.3,-12.125],[-2.45,-10.975]],["line",[-2.45,-10.975],[-2.45,-10.049657954]],["arc",[-2.45,-10.049657954],[-2.659655564,-9.387651654],[-3.212177986,-8.967025013]],["arc",[-3.212177986,-8.967025013],[0.0,9.525],[3.212177986,-8.967025013]],["arc",[3.212177986,-8.967025013],[2.659655564,-9.387651654],[2.45,-10.049657954]],["line",[2.45,-10.049657954],[2.45,-10.975]],["arc",[2.45,-10.975],[1.3,-12.125],[0.15,-10.975]],["line",[0.15,-10.975],[0.15,-5.472716419]],["arc",[0.15,-5.472716419],[0.397740491,-4.759675201],[1.034222222,-4.353849951]],["arc",[1.034222222,-4.353849951],[0.0,4.475],[-1.034222222,-4.353849951]],["arc",[-1.034222222,-4.353849951],[-0.397740491,-4.759675201],[-0.15,-5.472716419]],["line",[-0.15,-5.472716419],[-0.15,-10.975]]],"layer":"L06","winding":"P1"},{"contour":[["arc",[2.418176027,-10.706332225],[1.568667775,-12.093176027],[0.181823973,-11.243667775]],["line",[0.181823973,-11.243667775],[-0.034358278,-10.343932739]],["arc",[-0.034358278,-10.343932739],[-0.3928727,-9.749226756],[-1.0283737,-9.469322707]],["arc",[-1.0283737,-9.469322707],[-2.225270052,9.261414481],[5.218200938,-7.968437988]],["arc",[5.218200938,-7.968437988],[4.779237023,-8.506507202],[4.730043923,-9.199174392]],["line",[4.730043923,-9.199174392],[4.946226174,-10.098909428]],["arc",[4.946226174,-10.098909428],[4.096717922,-11.48575323],[2.709874121,-10.636244979]],["line",[2.709874121,-10.636244979],[1.424407782,-5.286226203]],["arc",[1.424407782,-5.286226203],[1.498708895,-4.535038828],[2.022766674,-3.991746483]],["arc",[2.022766674,-3.991746483],[-1.045468082,4.351163234],[0.011562335,-4.474985063]],["arc",[0.011562335,-4.474985063],[0.725241275,-4.720882398],[1.132709688,-5.356313449]],["line",[1.132709688,-5.356313449],[2.418176027,-10.706332225]]],"layer":"L08","winding":"P1"},{"contour":[["arc",[4.852515584,-9.84511135],[4.350516,-11.392042641],[2.80358471,-10.890043057]],["line",[2.80358471,-10.890043057],[2.383185039,-10.065711801]],["arc",[2.383185039,-10.065711801],[1.895654112,-9.571220757],[1.212346998,-9.447530881]],["arc",[1.212346998,-9.447530881],[-4.327380218,8.48524634],[6.935417129,-6.52882947]],["arc",[6.935417129,-6.52882947],[6.634306635,-7.154561256],[6.748298642,-7.839552949]],["line",[6.748298642,-7.839552949],[7.168698312,-8.663884204]],["arc",[7.168698312,-8.663884204],[6.666698728,-10.210815495],[5.119767438,-9.70881591]],["line",[5.119767438,-9.70881591],[2.619980233,-4.807164297]],["arc",[2.619980233,-4.807164297],[2.516729696,-4.05940601],[2.899359,-3.408715651]],["arc",[2.899359,-3.408715651],[-2.033073646,3.986506811],[1.056706963,-4.348447469]],["arc",[1.056706963,-4.348447469],[1.808083808,-4.420807445],[2.35272838,-4.943459737]],["line",[2.35272838,-4.943459737],[4.852515584,-9.84511135]]],"layer":"L10","winding":"P1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L01","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L03","winding":"S1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L05","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L07","winding":"S1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L09","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L11","winding":"S1"}],"land_diameter_mm":0.85,"layers":[{"name":"L01","signal":true,"thickness_mm":0.07,"z_mm":1.9700000000000002},{"name":"D01","signal":false,"thickness_mm":0.127,"z_mm":1.8430000000000002},{"name":"L02","signal":true,"thickness_mm":0.07,"z_mm":1.7730000000000001},{"name":"D02","signal":false,"thickness_mm":0.127,"z_mm":1.6460000000000001},{"name":"L03","signal":true,"thickness_mm":0.07,"z_mm":1.576},{"name":"D03","signal":false,"thickness_mm":0.127,"z_mm":1.449},{"name":"L04","signal":true,"thickness_mm":0.07,"z_mm":1.379},{"name":"D04","signal":false,"thickness_mm":0.127,"z_mm":1.252},{"name":"L05","signal":true,"thickness_mm":0.07,"z_mm":1.182},{"name":"D05","signal":false,"thickness_mm":0.127,"z_mm":1.055},{"name":"L06","signal":true,"thickness_mm":0.07,"z_mm":0.9850000000000001},{"name":"D06","signal":false,"thickness_mm":0.127,"z_mm":0.8580000000000001},{"name":"L07","signal":true,"thickness_mm":0.07,"z_mm":0.788},{"name":"D07","signal":false,"thickness_mm":0.127,"z_mm":0.661},{"name":"L08","signal":true,"thickness_mm":0.07,"z_mm":0.591},{"name":"D08","signal":false,"thickness_mm":0.127,"z_mm":0.46399999999999997},{"name":"L09","signal":true,"thickness_mm":0.07,"z_mm":0.394},{"name":"D09","signal":false,"thickness_mm":0.127,"z_mm":0.267},{"name":"L10","signal":true,"thickness_mm":0.07,"z_mm":0.197},{"name":"D10","signal":false,"thickness_mm":0.127,"z_mm":0.07},{"name":"L11","signal":true,"thickness_mm":0.07,"z_mm":0.0}],"outline":[["line",[-13.701724978,-13.701724978],[13.701724978,-13.701724978]],["line",[13.701724978,-13.701724978],[13.701724978,13.701724978]],["line",[13.701724978,13.701724978],[-13.701724978,13.701724978]],["line",[-13.701724978,13.701724978],[-13.701724978,-13.701724978]]],"plating_percent":14.000000000000002,"sigma_S_m":44130128.09740543,"sites":[{"barrels":[[-6.731990029,-8.793232355],[-5.556475721,-9.57946776],[-5.751115173,-8.598592903],[-6.537350577,-9.774107211]],"kind":"in","winding":"P1"},{"barrels":[[-4.491384075,-10.122652522],[-3.164716219,-10.612501885],[-3.583125466,-9.704243275],[-4.072974828,-11.030911132]],"kind":"link","winding":"P1"},{"barrels":[[-2.002197796,-10.891823951],[-0.597802204,-11.058176049],[-1.216823951,-10.272802204],[-1.383176049,-11.677197796]],"kind":"link","winding":"P1"},{"barrels":[[0.597802204,-11.058176049],[2.002197796,-10.891823951],[1.216823951,-10.272802204],[1.383176049,-11.677197796]],"kind":"link","winding":"P1"},{"barrels":[[3.164716219,-10.612501885],[4.491384075,-10.122652522],[3.583125466,-9.704243275],[4.072974828,-11.030911132]],"kind":"link","winding":"P1"},{"barrels":[[5.556475721,-9.57946776],[6.731990029,-8.793232355],[5.751115173,-8.598592903],[6.537350577,-9.774107211]],"kind":"out","winding":"P1"},{"barrels":[[3.269488882,10.580693146],[1.894410881,10.911087591],[2.416752659,10.058351368],[2.747147104,11.433429369]],"kind":"in","winding":"S1"},{"barrels":[[0.707106781,11.051724978],[-0.707106781,11.051724978],[0.0,10.344618197],[0.0,11.75883176]],"kind":"link","winding":"S1"},{"barrels":[[-1.894410881,10.911087591],[-3.269488882,10.580693146],[-2.416752659,10.058351368],[-2.747147104,11.433429369]],"kind":"out","winding":"S1"}],"windings":[["P1","PM_W01"],["S1","PM_W02"]]},"mu_r":3000.0,"names":["P1","S1"],"primary":"P1","secondary":"S1","short_peak_A":1.0,"temp_C":100.0}')


def build_core_and_region(oProject, oDesign, oEditor):
    oProject.GetDefinitionManager().AddMaterial(["NAME:PM_Pad_Ferrite", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1, ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]], "permittivity:=", "1", "permeability:=", "3000", "conductivity:=", "0"])

    # Core assembly: dual ER halves, NOMINAL dims, ferrite.
    # Outer legs: leg-tip flats 17.500 mm apart; corner radii 0.80 / 0.80 mm (outside / leg tip).
    # PCB centered in the window: clearance 0.580 mm below / 0.580 mm above the copper
    # stack (budget requires >= cu2core_z at MMC window).
    # Leftover window space stays empty (vacuum).
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-2.580000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "CORE_BOT", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "CORE_BOT", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "2.000000mm"])
    oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm", "ZCenter:=", "-0.580000mm", "Radius:=", "4.000000mm", "Height:=", "1.600000mm", "WhichAxis:=", "Z", "NumSides:=", "0"],
        ["NAME:Attributes", "Name:=", "POLE_BOT", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_BOT_R", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_BOT_R", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_BOT_L", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_BOT_L", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.Unite(["NAME:Selections", "Selections:=", "CORE_BOT,POLE_BOT,LEG_BOT_R,LEG_BOT_L"],
        ["NAME:UniteParameters", "KeepOriginals:=", False])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '2.620000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "CORE_TOP", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "CORE_TOP", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "2.000000mm"])
    oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm", "ZCenter:=", "1.020000mm", "Radius:=", "4.000000mm", "Height:=", "1.600000mm", "WhichAxis:=", "Z", "NumSides:=", "0"],
        ["NAME:Attributes", "Name:=", "POLE_TOP", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_TOP_R", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_TOP_R", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_TOP_L", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_TOP_L", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.Unite(["NAME:Selections", "Selections:=", "CORE_TOP,POLE_TOP,LEG_TOP_R,LEG_TOP_L"],
        ["NAME:UniteParameters", "KeepOriginals:=", False])
    oEditor.CreateRegion(["NAME:RegionParameters", "+XPaddingType:=", "Percentage Offset", "+XPadding:=", "100", "-XPaddingType:=", "Percentage Offset", "-XPadding:=", "100", "+YPaddingType:=", "Percentage Offset", "+YPadding:=", "100", "-YPaddingType:=", "Percentage Offset", "-YPadding:=", "100", "+ZPaddingType:=", "Percentage Offset", "+ZPadding:=", "100", "-ZPaddingType:=", "Percentage Offset", "-ZPadding:=", "100"],
        ["NAME:Attributes", "Name:=", "Region", "Flags:=", "Wireframe#", "Color:=", "(255 255 255)", "Transparency:=", 1, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"vacuum\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])

# -*- coding: utf-8 -*-
"""AEDT IronPython runtime. Embedded verbatim in each standalone pad-port export."""
import math
import os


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


def _pp_edb_layers(edb, layout, spec):
    cell, val = edb.Cell, edb.Utility.Value
    layers = cell.LayerCollection()
    _pp_edb_check(layers.SetMode(cell.LayerCollectionMode.Overlapping), "explicit stack elevations")
    for item in spec["layers"]:
        signal = item["signal"]
        kind = cell.LayerType.SignalLayer if signal else cell.LayerType.DielectricLayer
        layer = cell.StackupLayer(item["name"], kind, val(item["thickness_mm"] * .001),
                                  val(item["z_mm"] * .001), "PM_Pad_Cu" if signal else "PM_Pad_Diel")
        if signal:
            _pp_edb_check(layer.SetFillMaterial("PM_Pad_Diel"), "dielectric filling")
        _pp_edb_check(layers.AddStackupLayerAtElevation(layer), "stack layer " + item["name"])
        _pp_layer_handle(layer)
    outline_layer = cell.Layer("PM_Outline", cell.LayerType.OutlineLayer)
    _pp_edb_check(layers.AddLayerBottom(outline_layer), "outline layer")
    _pp_layer_handle(outline_layer)
    _pp_edb_check(layout.SetLayerCollection(layers), "ordered PCB stackup")
    actual = layout.GetLayerCollection()
    signals = []
    for item in spec["layers"]:
        layer = _pp_layer_handle(_pp_edb_object(cell.Layer.FindByName(actual, item["name"]), item["name"]))
        if item["signal"]:
            signals.append(layer)
        if abs(float(layer.GetLowerElevation()) - .001 * item["z_mm"]) > 1.e-9:
            raise RuntimeError("Imported PCB elevation differs for " + item["name"])
    return signals


def _pp_edb_materials(edb, db, spec):
    definition = edb.Definition
    properties = definition.MaterialPropertyId
    for name, sigma, er in (("PM_Pad_Cu", spec["sigma_S_m"], 1.),
                            ("PM_Pad_Diel", 0., spec["er"])):
        material = _pp_edb_object(definition.MaterialDef.Create(db, name), name)
        for prop, magnitude in ((properties.Conductivity, sigma), (properties.Permittivity, er),
                                (properties.Permeability, 1.), (properties.DielectricLossTangent, 0.),
                                (properties.MagneticLossTangent, 0.)):
            _pp_edb_check(material.SetProperty(prop, edb.Utility.Value(magnitude)), name + " material data")


def _pp_edb_padstack(edb, db, name, layers, diameter_mm, hole_mm=None, plating=None):
    from System import Array
    definition, val = edb.Definition, edb.Utility.Value
    zero = val(0.)
    data = definition.PadstackDefData.Create()
    _pp_edb_check(data.SetMaterial("PM_Pad_Cu"), name + " material")
    circle = definition.PadGeometryType.Circle
    if hole_mm is not None:
        hole = Array[val]([val(hole_mm * .001)])
        _pp_edb_check(data.SetHoleParameters(circle, hole, zero, zero, zero), name + " drill")
        _pp_edb_check(data.SetHoleRange(definition.PadstackHoleRange.Through), name + " hole range")
        _pp_edb_check(data.SetHolePlatingPercentage(val(plating)), name + " plating")
    size = Array[val]([val(diameter_mm * .001)])
    for layer in layers:
        _pp_edb_check(data.SetPadParameters(layer.GetName(), definition.PadType.RegularPad,
                                            circle, size, zero, zero, zero), name + " land")
    pad = _pp_edb_object(definition.PadstackDef.Create(db, name), name)
    _pp_edb_check(pad.SetData(data), name + " padstack definition")
    return pad


def _pp_edb_contacts(edb, db, layout, spec, signals, nets):
    """Use the through barrels for conduction. Put port pins on top copper only."""
    from System.Collections.Generic import List
    val, cell = edb.Utility.Value, edb.Cell
    top, bottom = signals[0], signals[-1]
    barrel_def = _pp_edb_padstack(edb, db, "PM_Through", signals, spec["land_diameter_mm"],
                                  spec["drill_mm"], spec["plating_percent"])
    contact_def = _pp_edb_padstack(edb, db, "PM_TopContact", [top], spec["contact_diameter_mm"])
    ports = dict(spec["windings"])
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
            _pp_edb_object(pad_instance.Create(layout, nets[winding], name, barrel_def, point, val(0.),
                                              top, bottom, None, None), name)
            if kind == "link":
                continue
            # Place each zero-height feed inside an existing surface annulus. It cannot
            # introduce copper outside the pad, fill its bore or feed a hidden foil.
            x_contact = x + spec["contact_offset_mm"]
            pt = edb.Geometry.PointData(val(.001 * x_contact), val(.001 * y))
            name = "%s_%s_%02d" % (ports[winding], kind.upper(), index + 1)
            pin = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, contact_def, pt,
                                                     val(0.), top, top, None, None), name)
            _pp_edb_check(pin.SetIsLayoutPin(True), "surface pin " + name)
            _pp_edb_object(edb.Definition.ComponentDefPin.Create(cmp_def, name), "definition pin " + name)
            all_pins.append(pin)
            pins.setdefault((winding, kind), []).append(pin)
    component = _pp_edb_object(cell.Hierarchy.Component.Create(layout, "PM_Lands", cmp_def.GetName()),
                               "terminal lands")
    for pin in all_pins:
        _pp_edb_check(component.AddMember(pin), "terminal land " + pin.GetName())
    _pp_edb_check(component.SetComponentType(edb.Definition.ComponentType.Other), "terminal component type")
    _pp_edb_check(component.SetPlacementLayer(top), "top-side port placement")

    for winding, port_name in spec["windings"]:
        terms = []
        for kind, is_reference in (("in", False), ("out", True)):
            members = List[pad_instance]()
            for pin in pins[(winding, kind)]:
                members.Add(pin)
            group = _pp_edb_object(cell.Hierarchy.PinGroup.Create(layout, port_name + "_" + kind, members),
                                   winding + " " + kind + " pad cluster")
            _pp_edb_check(group.SetNet(nets[winding]), "pad group net")
            terminal_name = port_name + ("_Ref" if is_reference else "")
            term = _pp_edb_object(cell.Terminal.PinGroupTerminal.Create(layout, nets[winding], terminal_name,
                                                                       group, is_reference), terminal_name)
            _pp_edb_check(term.SetBoundaryType(cell.Terminal.BoundaryType.PortBoundary), terminal_name)
            _pp_edb_check(term.SetIsCircuitPort(True), terminal_name + " circuit port")
            terms.append(term)
        _pp_edb_check(terms[0].SetReferenceTerminal(terms[1]), port_name + " reference")
        # Reference impedance is layout metadata. Applied I/V is set in Maxwell.
        _pp_edb_check(terms[0].SetImpedance(val(50.)), port_name + " reference impedance")


def build_pad_layout(desktop, directory, spec):
    """Return an on-disk single-cell EDB and the positive circuit port of each winding."""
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
        _pp_edb_contacts(edb, db, layout, spec, signals, nets)
        _pp_edb_check(db.Save(), "finished pad-port database")
    finally:
        db.Close()
    if not os.path.isfile(os.path.join(path, "edb.def")):
        raise RuntimeError("Missing edb.def after saving " + path)
    return path, spec["windings"]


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


# -*- coding: utf-8 -*-
"""Read physical, instantaneous waveforms from an AEDT transient A-Phi solution.

Embedded in the standalone IronPython script. Only board copper dissipates
power in the exported model. Time and all dependent variables are read in SI.
"""
import math


def _td_value_is_finite(x):
    return not (math.isnan(x) or math.isinf(x))


def _td_read_series(report, kind, solution, context, expr):
    rows = list(report.GetSolutionDataPerVariation(kind, solution, context,
                                                   ["Time:=", ["All"]], [expr]))
    if len(rows) != 1:
        raise ValueError("Expected one solved design variation for " + expr)
    data = rows[0]
    try:
        # Query each quantity separately because saved fields may span only the
        # final cycles, while terminal quantities are recorded from startup.
        times = list(map(float, data.GetSweepValues("Time", True)))
        values = list(map(float, data.GetRealDataValues(expr, True)))
        if len(times) != len(values) and data.IsPerQuantityPrimarySweep():
            times = list(map(float, data.GetPerQuantityPrimarySweepValues(expr, True)))
        if len(times) != len(values) or len(times) < 2:
            raise ValueError("Time and data lengths differ, or too few samples for " + expr)
        if data.IsDataComplex(expr):
            imag = list(map(float, data.GetImagDataValues(expr, True)))
            if len(imag) != len(values) or any(x != 0. for x in imag):
                raise ValueError("Expected a real transient waveform for " + expr)
        if not all(_td_value_is_finite(x) for x in times):
            raise ValueError("Nonfinite time in " + expr)
        if any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError("Time is duplicated or out of order for " + expr)
        # Before the first saved-field instant a reporter may return NaN.
        # Accept only a missing prefix; an interior gap can corrupt phase.
        start = 0
        while start < len(values) and not _td_value_is_finite(values[start]):
            start += 1
        if len(values) - start < 2 or not all(_td_value_is_finite(x) for x in values[start:]):
            raise ValueError("Nonfinite or insufficient saved samples in " + expr)
        return times[start:], values[start:]
    finally:
        # Older COM bindings can release the solution-data result only by GC.
        release = getattr(data, "ReleaseData", None)
        if release is not None:
            release()


def _td_report_quantities(report, solution, notes):
    catalog = {}
    for kind in report.GetAvailableReportTypes():
        if str(kind).lower() == "fields":
            continue
        for ctx in (["Domain:=", "Sweep"], []):
            try:
                categories = report.GetAllCategories(kind, "Data Table", solution, ctx)
            except Exception:
                continue
            for category in categories:
                if not any(tag in str(category).lower() for tag in ("loss", "current", "voltage", "terminal")):
                    continue
                try:
                    names = list(report.GetAllQuantities(kind, "Data Table", solution, ctx, category))
                except Exception as error:
                    notes.append("%s/%s: %s" % (kind, category, error))
                    continue
                for name in names:
                    key = str(name).lower().replace(" ", "")
                    entry = (str(kind), ctx, str(name))
                    if entry not in catalog.setdefault(key, []):
                        catalog[key].append(entry)
    notes.append("Reported terminal and loss quantities: " + ", ".join(sorted(catalog)))
    return catalog


def _td_catalog_series(report, solution, entries, notes):
    for kind, ctx, expr in entries:
        try:
            return _td_read_series(report, kind, solution, ctx, expr)
        except Exception as error:
            notes.append("%s/%s: %s" % (kind, expr, error))
    return None


def _td_contact_ids(port, quantity, catalog):
    # Prefer exact identities. Allow a component-qualified alias only when
    # unique; never choose a port from the order of a COM collection.
    info = port if isinstance(port, dict) else {"port": port}
    if info.get("positive") and info.get("negative"):
        return str(info["positive"]).lower(), str(info["negative"]).lower()
    alias = str(info["port"]).lower()
    stem = quantity + "("
    nodes = [key[len(stem):-1] for key in catalog if key.startswith(stem) and key.endswith(")")]
    for node in (alias, alias + "_t1"):
        if node in nodes:
            return node, node + "_ref"
    suffixes = ("_" + alias, "_" + alias + "_t1")
    matches = [node for node in nodes if node.endswith(suffixes)]
    if len(matches) == 1:
        return matches[0], matches[0] + "_ref"
    return None


def _td_common_time(series):
    """Trim initial unsaved fields. Require the same final time and sample nodes.

    All selected quantities come from one design and its fixed solver time step.
    Resampling terminal voltage on a slightly shifted grid would bias real power.
    """
    if not series:
        raise ValueError("AEDT supplied no usable terminal or field time history; see report diagnostics.")
    start = max(t[0] for t, v in series.values())
    canonical = None
    aligned = {}
    for key, (times, values) in series.items():
        tol = max(1e-18, 2e-10 * max(abs(times[-1]), abs(start)))
        i = 0
        while i < len(times) and times[i] < start - tol:
            i += 1
        trimmed = times[i:]
        if not trimmed or abs(trimmed[0] - start) > tol:
            raise ValueError("Saved transient grids have different time nodes at " + str(key))
        if canonical is None:
            canonical = trimmed
        elif len(canonical) != len(trimmed) or any(abs(a-b) > tol for a,b in zip(canonical, trimmed)):
            raise ValueError("Missing, shifted or truncated transient samples for " + str(key))
        aligned[key] = values[i:]
    if not canonical or len(canonical) < 2:
        raise ValueError("No overlapping transient waveforms")
    return canonical, aligned


def _td_field_series(design, report, solution, energy):
    fields = design.GetModule("FieldsReporter")
    fields.CalcStack("clear")
    # This exporter uses a linear core. Instantaneous Wmag = integral B.H/2.
    if energy:
        fields.EnterQty("B")
        fields.EnterQty("H")
        fields.CalcOp("Dot")
        fields.EnterScalar(.5)
        fields.CalcOp("*")
        label = "PM_Transient_Magnetic_J"
    else:
        fields.EnterQty("OhmicLoss")
        label = "PM_Transient_Copper_W"
    fields.EnterVol("AllObjects")
    fields.CalcOp("Integrate")
    fields.AddNamedExpression(label, "Fields")
    return _td_read_series(report, "Fields", solution, [], label)


def _td_positive_series(trace):
    # A returned all-zero trace can mean the geometry selection did not
    # include the layout component (both windings are inside that component).
    return trace is not None and min(trace[1]) >= 0 and max(trace[1]) > 0


def transient_read_traces(design, solution, actual_ports, notes):
    """Return synchronized SI series. The cycle reducer handles periodic power balance."""
    report = design.GetModule("ReportSetup")
    catalog = _td_report_quantities(report, solution, notes)
    traces = {}
    for port, actual in actual_ports.items():
        for code, quantity in (("V", "terminalvoltage"), ("I", "terminalcurrent")):
            ids = _td_contact_ids(actual, quantity, catalog)
            if ids is None:
                notes.append("No unique %s for port %s (%s)." % (quantity, port, actual))
                continue
            pos, neg = [_td_catalog_series(report, solution, catalog.get("%s(%s)" % (quantity, node), []),
                                           notes) for node in ids]
            if pos is None or (code == "V" and neg is None):
                notes.append("Missing measured %s for %s." % (code, port))
                continue
            traces[(port, code)] = pos
            if neg is not None:
                traces[(port, code + "_ref")] = neg

    # Global SolidLoss includes current in every foil, barrel and land. It
    # excludes core loss and is an instantaneous power, unlike TotalLoss.
    heat = _td_catalog_series(report, solution, catalog.get("solidloss", []), notes)
    source = "SolidLoss, all PCB copper"
    if not _td_positive_series(heat):
        try:
            heat = _td_field_series(design, report, solution, False)
            source = "integrated instantaneous OhmicLoss, all PCB copper"
        except Exception as error:
            notes.append("OhmicLoss field integral unavailable: " + str(error))
            heat = None
    if _td_positive_series(heat):
        traces["copper_W"] = heat
    else:
        source = None
        notes.append("No resolved copper heat waveform. Only a periodic mean terminal power can represent heat.")

    # A magnetic energy integral provides a second route to short inductance
    # if voltage is missing, or an energy-balance check for the power fallback.
    need_energy = source is None or any((name, "V") not in traces for name in actual_ports)
    if need_energy:
        try:
            energy = _td_field_series(design, report, solution, True)
            if _td_positive_series(energy):
                traces["magnetic_J"] = energy
        except Exception as error:
            notes.append("Magnetic energy unavailable: " + str(error))

    times, aligned = _td_common_time(traces)
    ports = {}
    for name in actual_ports:
        values = {}
        if (name, "V") in aligned:
            values["V"] = [a-b for a,b in zip(aligned[name,"V"], aligned[name,"V_ref"])]
        if (name, "I") in aligned:
            values["I"] = aligned[name, "I"]
            if (name, "I_ref") in aligned:
                reference = aligned[name, "I_ref"]
                # Use the latter half to avoid startup artifacts reported in
                # the first samples. Both nodes' currents point into the board.
                half = len(times)//2
                peak = max(abs(a) for a in values["I"][half:])
                imbalance = max(abs(a+b) for a,b in zip(values["I"][half:], reference[half:]))
                if imbalance > 1e-6 + .01*peak:
                    raise ValueError("Terminal currents disagree in winding %s (peak residual %.6g A)." %
                                     (name, imbalance))
            else:
                notes.append("No return-current trace for %s; using its identified positive node." % name)
        ports[name] = values
    return {"time_s": times, "ports": ports, "copper_W": aligned.get("copper_W"),
            "copper_source": source, "magnetic_J": aligned.get("magnetic_J")}


# -*- coding: utf-8 -*-
"""Periodic copper heat and terminal impedance from Maxwell Transient A-Phi.

This file is embedded in the self-contained IronPython script. Each value is
sampled in SI. The imposed waveform is A*sin(omega*t). Peak phasors use that
sine as their real axis, so an inductive drop has positive imaginary part.
"""
import io
import math
import os


def _td_finite(x):
    return not (math.isnan(x) or math.isinf(x))


def _td_csv(path, header, rows):
    def cell(x):
        if x is None:
            return u""
        if isinstance(x, float):
            return u"%.12g" % x
        return u'"%s"' % (u"%s" % x).replace('"', '""')
    with io.open(path, "w", encoding="utf-8") as out:
        for row in [header] + list(rows):
            out.write(u",".join(cell(x) for x in row) + u"\n")


def _td_delta(a, b, floor):
    return abs(a-b) / max(abs(a), abs(b), floor)


def _td_cycle_metrics(traces, drives, frequency, steps, cycles, tolerance):
    """Check three complete periods, including their endpoints, on the specified grid."""
    t = traces["time_s"]
    n = 3*steps + 1
    if len(t) < n:
        raise ValueError("Need all steps in three complete saved periods, including both endpoints.")
    start = len(t)-n
    times = t[start:]
    dt = 1. / (frequency*steps)
    for k, value in enumerate(times):
        expected = (cycles*steps - 3*steps + k)*dt
        if not _td_finite(value) or abs(value-expected) > 1.e-4*dt:
            raise ValueError("Transient grid does not cover the requested final three periods at the specified step.")

    channels = {}
    for tag in ("copper_W", "magnetic_J"):
        if traces.get(tag) is not None:
            channels[tag] = traces[tag]
    for name in drives:
        for q, y in traces["ports"].get(name, {}).items():
            if q in ("V", "I") and y is not None:
                channels[(name,q)] = y
    for key, y in list(channels.items()):
        if len(y) != len(t) or not all(_td_finite(x) for x in y[start:]):
            raise ValueError("Nonfinite or incomplete transient trace for %s" % (key,))
        channels[key] = y[start:]
    sin = [math.sin(2.*math.pi*frequency*x) for x in times]
    cos = [math.cos(2.*math.pi*frequency*x) for x in times]

    # A 0-V port and a 0-A port do no terminal work. For an imposed sinusoidal
    # current we can use the specified current if the reporter omits measured I.
    port_power = [0.]*n
    for name, (mode, peak) in drives.items():
        if not peak:
            continue
        v = channels.get((name, "V"))
        i = channels.get((name, "I"))
        if mode == "Current" and i is None:
            i = [peak*s for s in sin]
        if v is None or i is None:
            port_power = None
            break
        port_power = [p + a*b for p, a, b in zip(port_power, v, i)]
    if port_power is not None:
        channels["terminal_input_W"] = port_power
    if "copper_W" not in channels and port_power is None:
        raise ValueError("No PCB loss trace or differential voltage on all driven current ports.")

    periods = []
    for period in range(3):
        metrics = {}
        k = period*steps
        # Composite trapezoid on an integer period is exact for periodic,
        # uniformly sampled sinusoids below Nyquist (including their square).
        def avg(y):
            return (.5*(y[0] + y[-1]) + math.fsum(y[1:-1]))/steps
        for key, y in channels.items():
            block = y[k:k+steps+1]
            mean = avg(block)
            if isinstance(key,tuple):
                re_part = 2.*avg([x*sin[k+j] for j,x in enumerate(block)])
                im_part = 2.*avg([x*cos[k+j] for j,x in enumerate(block)])
                metrics[key] = complex(re_part, im_part)
                metrics[(key[0],key[1]+"dc")] = mean
            else:
                metrics[key] = mean
        periods.append(metrics)

    p = periods[-1]
    observed_ports = dict((name, dict((q,p[(name,q)]) for q in ("V","I") if (name,q) in p))
                          for name in drives)
    field = p.get("copper_W")
    if field is not None and field <= 0:
        field = None
    watts = p.get("terminal_input_W")
    if field is None and watts is None:
        raise ValueError("No positive copper loss or observable total input power.")
    source = (traces.get("copper_source") or "PCB copper heat") if field is not None else "period-average terminal input"
    issues = []
    worst = (0., "none")
    for key, value in p.items():
        # The terminal estimator is ill-conditioned in an inductive open
        # run. When a copper trace exists evaluate its disagreement separately.
        if key == "terminal_input_W" and field is not None:
            continue
        floor = 1.e-12
        if isinstance(key,tuple):
            name, q = key
            is_dc = q.endswith("dc")
            axis = q[0]
            # Bound drift of zero/open channels with a small absolute tolerance.
            floor = 1.e-7 if axis=="I" else 1.e-8
            fundamental = abs(p[(name,axis)])
            if is_dc:
                ratio = abs(value) / max(fundamental, floor/tolerance)
                worst = max(worst, (ratio, name+" "+q+" residual"))
                # DC should vanish in this linear zero-mean model, even when
                # a long decay changes negligibly from one period to the next.
                for a,b in zip(periods[:-1], periods[1:]):
                    change = abs(b[key]-a[key])/max(fundamental, floor/tolerance)
                    worst = max(worst, (change, name+" "+q+" drift"))
                continue
            floor /= tolerance
        for a, b in zip(periods[:-1], periods[1:]):
            change = _td_delta(a[key],b[key],floor)
            worst = max(worst, (change, str(key)))
    # A drifting magnetic-energy reservoir can supply mean terminal work.
    # In the fallback guard compare J/s against watts, never against volt-amperes.
    if field is None and "magnetic_J" in channels and watts is not None:
        energy = channels["magnetic_J"]
        for k in (0,steps,2*steps):
            ratio = abs((energy[k+steps]-energy[k])*frequency) / max(abs(watts),1.e-12)
            worst = max(worst, (ratio,"stored-energy drift / terminal power"))
    if worst[0] > tolerance:
        issues.append("cycle/DC residual %.3g%% on %s" % (100.*worst[0], worst[1]))
    for name, (mode, expected) in drives.items():
        quantity = "I" if mode=="Current" else "V"
        measured = observed_ports[name].get(quantity)
        allowed_error = .01*abs(expected) if expected else 1.e-5
        if measured is not None and abs(measured-expected) > allowed_error:
            raise ValueError("%s imposed %s %.8g, observed fundamental %s" % (name, quantity, expected, measured))
    return dict(ports=observed_ports, copper_W=field, terminal_W=watts, source=source,
                energy_J=p.get("magnetic_J"), residual=worst[0], residual_channel=worst[1],
                issues=issues, cycles=cycles, steps=steps)


def _td_case_specs(names, primary, secondary, amplitude):
    cases = []
    for i,a in enumerate(names):
        cases.append(("Open%02d" % (i+1), (a,a),
                      dict((x,("Current",float(x==a))) for x in names)))
    for i,a in enumerate(names):
        for j in range(i+1,len(names)):
            b = names[j]
            cases.append(("Pair%02d_%02d" % (i+1,j+1), (a,b),
                          dict((x,("Current",float(x in (a,b)))) for x in names)))
    if secondary is not None:
        drives = dict((x,("Current",0.)) for x in names)
        drives[primary] = ("Current",amplitude)
        drives[secondary] = ("Voltage",0.)
        cases.append(("DirectShort",None,drives))
    return cases


def _td_extract(names, primary, secondary, amplitude, results, frequency):
    """All other winding currents are constrained to zero in each basis run."""
    omega = 2.*math.pi*frequency
    rac, z = {}, {}
    for i,a in enumerate(names):
        for j,b in enumerate(names):
            single_a, single_b = results[(a,a)], results[(b,b)]
            pa, pb = single_a["accepted_W"], single_b["accepted_W"]
            if a==b:
                rac[a,b] = 2.*pa if pa is not None else None
            else:
                pair = results[(a,b) if i<j else (b,a)]["accepted_W"]
                rac[a,b] = pair-pa-pb if None not in (pair,pa,pb) else None
            v = single_b["ports"][a].get("V")
            i_drive = single_b["ports"][b].get("I",1.+0j)
            if v is not None and not single_b["issues"]:
                z[a,b] = v / i_drive
    short = {}
    if secondary is not None:
        sc = results[None]
        i = sc["ports"][primary].get("I",complex(amplitude))
        v = sc["ports"][primary].get("V") if not sc["issues"] else None
        isec = sc["ports"][secondary].get("I") if not sc["issues"] else None
        short["Ipri_peak_real_A"], short["Ipri_peak_imag_A"] = i.real, i.imag
        if v is not None:
            zin = v/i
            short["Vpri_peak_real_V"], short["Vpri_peak_imag_V"] = v.real,v.imag
            short["Rsc_terminal_mOhm"] = 1.e3*zin.real
            short["Lsc_terminal_nH"] = 1.e9*zin.imag/omega
        if isec is not None:
            short["Isec_peak_real_A"],short["Isec_peak_imag_A"] = isec.real,isec.imag
        if sc["accepted_W"] is not None:
            short["PCB_copper_W"] = sc["accepted_W"]
            short["Rsc_copper_mOhm"] = 2000.*sc["accepted_W"]/(abs(i)**2)
        if not sc["issues"] and sc["energy_J"] is not None and sc["energy_J"]>0:
            short["Wmag_avg_J"] = sc["energy_J"]
            short["Lsc_energy_nH"] = 4.e9*sc["energy_J"]/(abs(i)**2)
        p,s = primary,secondary
        def copper_at_ratio(ratio):
            return 1000.*(rac[p,p] + 2.*rac[p,s]*ratio.real + rac[s,s]*abs(ratio)**2)
        has_copper = all(rac[k] is not None for k in ((p,p),(p,s),(s,s)))
        if isec is not None and has_copper:
            short["Rsc_from_copper_matrix_at_measured_I_mOhm"] = copper_at_ratio(isec/i)
        if (s,p) in z and (s,s) in z and abs(z[s,s])>0 and has_copper:
            # Predict secondary current from independent basis voltages; compute
            # heat from the Rac matrix, immune to cancellation in Re(Zin).
            short["Rsc_from_copper_matrix_mOhm"] = copper_at_ratio(-z[s,p]/z[s,s])
        if all(k in z for k in ((p,p),(p,s),(s,p),(s,s))) and abs(z[s,s])>0:
            ratio = -z[s,p]/z[s,s]
            reduced = z[p,p] + z[p,s]*ratio
            short["Rsc_from_terminal_matrix_mOhm"] = 1.e3*reduced.real
            short["Lsc_from_terminal_matrix_nH"] = 1.e9*reduced.imag/omega
            short["Isec_over_Ipri_from_terminal_matrix_real"] = ratio.real
            short["Isec_over_Ipri_from_terminal_matrix_imag"] = ratio.imag
    return rac, z, short


def td_write_comparison(directory, names, frequency_hz, primary, secondary, analyze_case,
                        short_peak_A=1., steps_per_cycle=64, cycles=8, max_cycles=32,
                        repeat_tolerance=.005, refine=True):
    """Compare periodic time-domain drives at one frequency and optionally half the time step."""
    names = list(names)
    if (not names or len(set(names)) != len(names) or primary not in names
            or secondary is not None and (secondary==primary or secondary not in names)):
        raise ValueError("Invalid transient winding selection.")
    if not (_td_finite(frequency_hz) and frequency_hz>0 and _td_finite(short_peak_A) and short_peak_A>0):
        raise ValueError("Transient frequency and peak current must be positive and finite.")
    if (any(int(x)!=x for x in (steps_per_cycle,cycles,max_cycles)) or steps_per_cycle<16 or cycles<3
            or max_cycles<cycles or not 0<repeat_tolerance<1):
        raise ValueError("Use at least 16 steps/cycle, three periods, and a valid maximum duration and tolerance.")
    steps_per_cycle,cycles,max_cycles = int(steps_per_cycle),int(cycles),int(max_cycles)
    step_limit = .05
    cases = _td_case_specs(names,primary,secondary,short_peak_A)
    levels, convergence, run_rows, warnings = [], [], [], []
    conv_columns = ("case","steps_per_cycle","cycles","periodic","worst_cycle_error_pct","test",
                    "mean_PCB_Joule_W","mean_terminal_input_W","power_source")
    for steps in ([steps_per_cycle,2*steps_per_cycle] if refine else [steps_per_cycle]):
        results = {}
        for label,key,drives in cases:
            duration = cycles
            while True:
                run = "%s_s%d_c%d" % (label,steps,duration)
                traces = analyze_case(run,drives,steps,duration)
                record = _td_cycle_metrics(traces,drives,frequency_hz,steps,duration,repeat_tolerance)
                convergence.append((run,steps,duration,"settled" if not record["issues"] else "unsettled",
                                    100.*record["residual"],record["residual_channel"],record["copper_W"],
                                    record["terminal_W"],record["source"]))
                _td_csv(os.path.join(directory,"transient_convergence.csv"),conv_columns,convergence)
                if not record["issues"] or duration==max_cycles:
                    break
                duration = min(2*duration,max_cycles)
            results[key] = record
            power = record["copper_W"]
            if record["issues"]:
                warnings.append("%s: %s. Increase TRANSIENT_SETTINGS['max_cycles']." % (run,", ".join(record["issues"])))
                power = None
            elif power is None:
                power = record["terminal_W"]
                if power is None or power <= 0:
                    warnings.append("%s: no positive copper heat or positive mean input power." % run)
                    power = None
            record["accepted_W"] = power
            for name in names:
                v,i = record["ports"][name].get("V"), record["ports"][name].get("I")
                run_rows.append((run,name,drives[name][0],drives[name][1],None if v is None else v.real,
                                 None if v is None else v.imag,None if i is None else i.real,
                                 None if i is None else i.imag,record["copper_W"],record["terminal_W"],
                                 record["energy_J"],record["source"]))
            _td_csv(os.path.join(directory,"pad_port_runs.csv"),
                    ("case","port","source","source_value_peak_SI","V_real_V","V_imag_V","I_real_A","I_imag_A",
                     "average_PCB_Joule_W","average_terminal_input_W","average_magnetic_J","power_source"),run_rows)
        levels.append(results)

    final = levels[-1]
    coarse = levels[0] if refine else None
    for label,key,drives in cases:
        record = final[key]
        if record["copper_W"] is None:
            # Mean terminal work is a copper estimator only in a periodic lossless-core/dielectric
            # model. Check this small real number, distinct from its much larger reactive component.
            previous = coarse[key]["accepted_W"] if coarse is not None else None
            power = record["accepted_W"]
            if (power is None or previous is None or _td_delta(power,previous,1.e-12)>step_limit):
                record["accepted_W"] = None
                warnings.append("%s: terminal-only copper estimate unavailable without settled, "
                                "time-step-consistent positive input power." % label)
    rac,z,short = _td_extract(names,primary,secondary,short_peak_A,final,frequency_hz)
    old_r,_,old_short = _td_extract(names,primary,secondary,short_peak_A,coarse,frequency_hz) if refine else ({},{},{})
    header = ["Transient pad ports | %.6g kHz" % (frequency_hz/1000.),
              "Peak sine reference, positive current into IN. Copper resistance matrix (mOhm).",
              "Rows and columns: " + ", ".join(names)]
    matrix_rows = []
    omega = 2.*math.pi*frequency_hz
    for i,a in enumerate(names):
        display = []
        for j,b in enumerate(names):
            r = rac[a,b]
            old = old_r.get((a,b))
            err = 100.*_td_delta(r,old,1.e-6) if old is not None and r is not None else None
            if i<=j and refine and err is None:
                warnings.append("R(%s,%s): two accepted step sizes are unavailable." % (a,b))
            if i<=j and err is not None and err>100.*step_limit:
                warnings.append("R(%s,%s): time-step change %.4g%%. Increase TRANSIENT_SETTINGS['steps_per_cycle']." % (a,b,err))
            terminal = z.get((a,b))
            display.append("unavailable" if r is None else "%.5f" % (1.e3*r))
            matrix_rows.append((a,b,frequency_hz,None if r is None else 1.e3*r,
                                None if terminal is None else 1.e3*terminal.real,
                                None if terminal is None else 1.e6*terminal.imag/omega,
                                None if old is None else 1.e3*old,err))
        header.append(a+"   "+"   ".join(display))
    _td_csv(os.path.join(directory,"rac_matrix.csv"),
            ("row_port","column_port","frequency_Hz","Rac_mOhm","Rterminal_mOhm",
             "Lterminal_uH","coarse_Rac_mOhm","Rac_timestep_change_pct"),matrix_rows)

    if secondary is not None:
        header.extend(["","Direct short: drive "+primary+", floating 0 V on "+secondary])
        rows = [("frequency_Hz",frequency_hz),("primary_peak_A",short_peak_A)]
        for key in sorted(short):
            value = short[key]
            rows.append((key,value))
            if key.startswith(("Lsc","Rsc")) or key.startswith("Isec_peak"):
                header.append("%s = %.8g" % (key,value))
            if refine and key.startswith(("Lsc","Rsc")) and key not in old_short:
                warnings.append("%s: no accepted coarse value for time-step comparison." % key)
            if key.startswith(("Lsc","Rsc")) and key in old_short:
                error = _td_delta(value,old_short[key],.001)
                rows.append((key+"_timestep_change_pct",100.*error))
                if error>step_limit:
                    warnings.append("%s: time-step change %.4g%%." % (key,100.*error))
        if "Lsc_terminal_nH" not in short:
            warnings.append("Independent terminal Lsc unavailable: missing primary voltage or unsettled direct short.")
        if "Lsc_from_terminal_matrix_nH" not in short:
            warnings.append("Matrix-reduced short unavailable: an open-port transfer voltage is missing.")
        if "Rsc_from_copper_matrix_mOhm" not in short:
            warnings.append("Copper-matrix short prediction unavailable: need accepted Rac and secondary basis voltages.")
        _td_csv(os.path.join(directory,"direct_short.csv"),("quantity","value"),rows)

    source_text = ["%s: %s" % (label,final[key]["source"]) for label,key,drives in cases]
    header += ["", "Copper power source per drive: " + " | ".join(source_text)]
    checks = [(abs(s["terminal_W"]-s["copper_W"])/s["copper_W"],label) for label,k,d in cases
              for s in [final[k]] if s["terminal_W"] is not None and s["copper_W"] is not None]
    if checks:
        difference,label = max(checks)
        if difference > step_limit:
            warnings.append("Terminal power differs from PCB field heat by %.4g%% in %s. "
                            "Review terminal real impedances and prefer converged copper heat." % (100.*difference,label))
        header.append("Largest PCB field heat vs mean terminal input difference: %.4g%% (%s)." % (100.*difference,label))
    if not refine:
        warnings.append("Single time step only. Enable TRANSIENT_SETTINGS['refine'] to check discretization.")
    header += ["", "Convergence: " + ("review diagnostics" if warnings else "passed periodic and time-step checks")]
    header.extend(warnings)
    header.extend(["", "Cycle checks use three complete periods including DC offset. "
                   "Step comparison target is 5% on extracted quantities.",
                   "Terminal R is Re(V1/I1); large reactive voltages can obscure milliohm losses. "
                   "Independent direct short and matrix reduction are reported separately.",
                   "See transient_convergence.csv for all attempts and pad_port_runs.csv for heat and peak phasors."])
    with io.open(os.path.join(directory,"pad_port_summary.txt"),"w",encoding="utf-8") as out:
        out.write(u"\n".join(header)+u"\n")


# -*- coding: utf-8 -*-
"""Maxwell 3D Transient A-Phi assembly, embedded in the standalone IronPython export."""
import io
import os
import re
import traceback


def _td_formulation(version):
    match = re.search(r"(20\d{2})\.(\d+)", str(version))
    if not match:
        raise RuntimeError("Could not identify the AEDT release from " + str(version))
    release = tuple(map(int, match.groups()))
    if release < (2024, 2):
        raise RuntimeError("This transient layout export requires AEDT 2024 R2 or newer. Found " + str(version))
    # The native solution/setup identifiers changed with the Maxwell solver names.
    return "TransientAPhiFormulation" if release < (2025, 2) else "Transient APhi"


def _td_sine_text(value):
    """Normalize trivial display formatting when AEDT reads back a time expression."""
    compact = re.sub(r"\s+", "", str(value)).lower()
    compact = re.sub(r"(\d)(?:a|hz)(?=[*)])", r"\1", compact)
    compact = re.sub(r"(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?",
                     lambda match: "%.12g" % float(match.group()), compact)
    return re.sub(r"^1\*(?=sin\()", "", compact)


def _td_set_drives(design, ports, drives, frequency_hz):
    """Set sine drives at physical positive nodes; zero-voltage shorts are floating."""
    if set(drives) != set(ports):
        raise ValueError("Each pad port requires an explicit drive")
    excitations = design.GetChildObject("Excitations")
    for winding, port in ports.items():
        mode, amplitude = drives[winding]
        if mode not in ("Current", "Voltage") or (mode == "Voltage" and amplitude != 0):
            raise ValueError("Use current drives and a floating zero-volt short for the transient comparison")
        node = excitations.GetChildObject(port)
        _pad_set_choice(node, "Excitation Type", mode)
        node = excitations.GetChildObject(port)
        properties = list(node.GetPropNames())
        reference = next((p for p in ("Ground Terminal", "Negative Terminal") if p in properties), None)
        if reference is None or mode not in properties:
            raise RuntimeError("Cannot access %s source and reference on proxy %s: %s" % (mode, port, properties))
        _pad_set_choice(node, reference, "Floating" if mode == "Voltage" else "Ideal Ground")
        unit = "A" if mode == "Current" else "V"
        if amplitude == 0:
            node.SetPropValue(mode, "0" + unit)
            if _pad_read_si(node.GetPropValue(mode), unit) != 0:
                raise RuntimeError("Maxwell did not apply a zero %s at %s" % (mode, port))
        else:
            # AEDT's 2024 R2 ECAD tutorial uses SI coefficients and the reserved
            # Time variable in the proxy's Current expression. All drives use peak A.
            expression = "%.12g*sin(2*pi*%.12g*Time)" % (amplitude, frequency_hz)
            node.SetPropValue(mode, expression)
            actual = node.GetPropValue(mode)
            if _td_sine_text(actual) != _td_sine_text(expression):
                raise RuntimeError("Expected %s at %s; Maxwell returned %s" % (expression, port, actual))


def _td_setup_args(frequency_hz, steps_per_cycle, cycles):
    step = 1. / (float(frequency_hz) * steps_per_cycle)
    stop = float(cycles) / frequency_hz
    # Use the documented "Every N Steps" time window. Scalar time histories
    # are available throughout; expensive full fields only cover the final
    # three periods. Start one step early so AEDT's comparison of rounded
    # time values cannot discard the boundary sample used in cycle averaging.
    start = max(0., (cycles - 3.) / frequency_hz - step)
    return ["NAME:Setup1", "Enabled:=", True, ["NAME:MeshLink", "ImportMesh:=", False],
            "StopTime:=", "%.16gs" % stop, "TimeStep:=", "%.16gs" % step,
            "OutputPerObjectSolidLoss:=", True, "FastReachSteadyState:=", False,
            "AutoDetectSteadyState:=", False, "IsGeneralTransient:=", True,
            "IsHalfPeriodicTransient:=", False, "SaveFieldsType:=", "Every N Steps",
            "N Steps:=", "1", "Steps From:=", "%.16gs" % start, "Steps To:=", "%.16gs" % stop]


def _td_build_case(project, path, label, formulation, edb_path, bindings):
    """Build on a newly inserted design so imported layout ports stay native to this project."""
    project.InsertDesign("Maxwell 3D", label, formulation, "")
    design = project.SetActiveDesign(label)
    actual = str(design.GetSolutionType())
    if re.sub("[^a-z]", "", actual.lower()) not in ("transientaphi", "transientaphiformulation"):
        raise RuntimeError("Expected Maxwell Transient A-Phi, found " + actual)
    project.SaveAs(path, False)
    editor = design.SetActiveEditor("3D Modeler")
    editor.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    _pad_insert_component(project, editor, edb_path)
    ports = _pad_proxy_names(design, bindings)
    build_core_and_region(project, design, editor)
    # A-Phi defaults to normal flux at the outer boundary. Apply the
    # tangential flux used by the conventional Eddy Current benchmark.
    region_faces = [int(face_id) for face_id in editor.GetFaceIDs("Region")]
    if len(set(region_faces)) != 6 or len(region_faces) != 6:
        raise RuntimeError("Expected six exterior faces on the rectangular vacuum Region; found %s" % region_faces)
    design.GetModule("BoundarySetup").AssignFluxTangential(["NAME:PM_OuterFlux", "Faces:=", region_faces])
    # Maxwell's 2024 R2 ECAD example recommends the Classic/Phi mesher.
    # The layout contains real solid copper, not stranded source conductors.
    design.GetModule("MeshSetup").InitialMeshSettings(["NAME:MeshSettings",
        ["NAME:GlobalSurfApproximation", "CurvedSurfaceApproxChoice:=", "UseSlider", "SliderMeshSettings:=", 5],
        ["NAME:GlobalCurvilinear", "Apply:=", False],
        ["NAME:GlobalModelRes", "UseAutoLength:=", True],
        "MeshMethod:=", "AnsoftClassic", "AllowPhiForLayeredGeometry:=", True])
    return design, ports


def run_transient_padport_aedt(desktop, directory, layout_spec, names, frequency_hz,
                               primary, secondary, short_peak_A=1., settings=None):
    """Solve each drive in an independent project referencing the same physical winding layout."""
    formulation = _td_formulation(desktop.GetVersion())
    edb_path, bindings = build_pad_layout(desktop, directory, layout_spec)
    if [w for w, port in bindings] != list(names):
        raise ValueError("Layout winding order differs from the requested matrix")
    cases_dir = os.path.join(directory, "cases")
    os.mkdir(cases_dir)

    def analyze_case(label, drives, steps_per_cycle, cycles):
        if not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", label):
            raise ValueError("Invalid transient case name " + str(label))
        case_dir = os.path.join(cases_dir, label)
        os.mkdir(case_dir)
        # AEDT identifies open projects by name even if saved in different directories.
        open_names = set(str(name).lower() for name in (desktop.GetProjectList() or []))
        stem = label
        suffix = 2
        while stem.lower() in open_names:
            stem = "%s_%d" % (label, suffix)
            suffix += 1
        path = os.path.join(case_dir, stem + ".aedt")
        notes = ["Project: " + path, "Case: " + label, "Solver: " + formulation,
                 "Frequency (Hz): %.12g" % frequency_hz, "Steps per period: %d" % steps_per_cycle,
                 "Simulated periods: %d" % cycles,
                 "Outer boundary: Flux Tangential on the six exterior vacuum Region faces.",
                 "Volume fields are saved at each time step in the final three periods."]
        stage = "building case geometry"
        try:
            project = desktop.NewProject()
            case, ports = _td_build_case(project, path, label, formulation, edb_path, bindings)
            stage = "assigning pad excitations and transient setup"
            _td_set_drives(case, ports, drives, frequency_hz)
            case.GetModule("AnalysisSetup").InsertSetup(formulation, _td_setup_args(frequency_hz, steps_per_cycle, cycles))
            project.Save()
            stage = "validating and solving"
            if int(case.ValidateDesign()) != 1:
                raise RuntimeError("Maxwell validation failed for " + label + ". See Message Manager.")
            desktop.AddMessage(project.GetName(), label, 0, "Solving " + label)
            case.Analyze("Setup1")
            project.Save()
            stage = "reading transient results"
            traces = transient_read_traces(case, "Setup1 : Transient", ports, notes)
            project.Save()
            stage = "closing the saved case"
            desktop.CloseProject(project.GetName())
            return traces
        except Exception:
            notes.extend(["Stopped while " + stage, traceback.format_exc()])
            raise
        finally:
            with io.open(os.path.join(directory, label + "_report_notes.txt"), "w", encoding="utf-8") as out:
                out.write(u"\n".join(notes) + u"\n")

    return td_write_comparison(directory, names, frequency_hz, primary, secondary,
                               analyze_case, short_peak_A=short_peak_A, **(settings or {}))



def run_padport_comparison(desktop):
    import io
    import os
    import tempfile
    import traceback
    model = dict(PAD_MODEL)
    layout = dict(model["layout"])
    if MATCH_JUMPER_BARRELS:
        layout.update(LEGACY_BARREL_CONTACTS)
    model["contact_geometry"] = "jumper-model barrels" if MATCH_JUMPER_BARRELS else "PCB annular lands"
    model["top_contact_diameter_mm"] = layout["contact_diameter_mm"]
    model["land_diameter_mm"] = layout["land_diameter_mm"]
    model["formulation"] = "Transient A-Phi"
    model["transient_settings"] = dict(TRANSIENT_SETTINGS)
    # Prefer the user's AEDT projects directory even if no project is active.
    try:
        base = desktop.GetProjectDirectory()
    except Exception:
        base = None
    if not base or not os.path.isdir(base):
        base = os.path.expanduser("~")
    directory = tempfile.mkdtemp(prefix="PM_TransientPadPort_", dir=base)
    desktop.AddMessage("", "", 0, "Pad-port comparison output: " + directory)
    try:
        with io.open(os.path.join(directory, "run_inputs.json"), "w", encoding="utf-8") as stream:
            stream.write(u"%s" % json.dumps(dict((k, v) for k, v in model.items() if k != "layout"),
                                            sort_keys=True, indent=2))
        run_transient_padport_aedt(desktop, directory, layout, model["names"], model["frequency_hz"],
                         model["primary"], model["secondary"], model["short_peak_A"], settings=TRANSIENT_SETTINGS)
    except Exception:
        with io.open(os.path.join(directory, "run_error.txt"), "w", encoding="utf-8") as stream:
            stream.write(u"%s" % traceback.format_exc())
        desktop.AddMessage("", "", 2, "Pad-port comparison stopped. See run_error.txt in " + directory)
        raise
    desktop.AddMessage("", "", 0, "Pad-port comparison complete: " + directory)
    return directory


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run_padport_comparison(oDesktop)
